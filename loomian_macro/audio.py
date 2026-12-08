"""Deteksi suara gleam dari audio game (WASAPI loopback = audio yang keluar dari
speaker/headphone default, tanpa mikrofon).

Ciri suara gleam (diukur dari rekaman Loomian Legacy, 48 kHz): dua nada murni
yang berbunyi bersamaan, ~2087 Hz dan ~8383 Hz, bertahan lebih dari 1 detik.
Di sekitarnya (+-500 Hz) energi jauh lebih kecil: rasio puncak/sekitar 50-65 dB
pada gleam, sedangkan musik encounter paling tinggi ~14 dB di 8383 Hz. Karena
yang dipakai rasio (bukan volume mutlak), volume game tidak mempengaruhi.

GleamDetector murni numpy (bisa diuji dengan file audio). LoopbackListener
membungkusnya dengan thread penangkap audio (pustaka PyAudioWPatch).
"""

import collections
import math
import queue
import threading
import time

from runner import MacroError

# Frekuensi nada gleam (Hz) dan lebar jendela pencarian puncaknya.
GLEAM_FREQS = (2087.0, 8383.0)
PEAK_HALF_WIDTH = 30.0       # puncak dicari di f +- 30 Hz
REF_OUTER = 500.0            # pembanding: median spektrum f +- 500 Hz ...
REF_INNER = 90.0             # ... di luar f +- 90 Hz

FRAME = 4096                 # sampel per analisis (~85 ms pada 48 kHz)
HOP = 2048

# Satu frame dianggap "gleam" kalau SEMUA nada punya rasio >= RATIO_DB dan
# amplitudo puncak >= MIN_PEAK (menahan derau saat hampir hening).
RATIO_DB = 18.0
MIN_PEAK = 1e-4              # amplitudo sinus, skala 0..1 (-80 dBFS)

# Gleam terdeteksi kalau >= HITS_NEEDED dari WINDOW_FRAMES frame terakhir "gleam".
HITS_NEEDED = 3
WINDOW_FRAMES = 8


def _np():
    try:
        import numpy as np
    except ImportError:
        raise MacroError(
            "Library belum terinstall. Jalankan: pip install -r requirements.txt"
        )
    return np


class GleamDetector:
    """Terima sampel mono (float -1..1), kabari kalau suara gleam terdengar."""

    def __init__(self, samplerate):
        np = _np()
        self.np = np
        self.samplerate = float(samplerate)
        self.window = np.hanning(FRAME)
        self.scale = 2.0 / self.window.sum()  # magnitudo -> amplitudo sinus
        freqs = np.fft.rfftfreq(FRAME, 1.0 / self.samplerate)
        self.bands = []
        for f0 in GLEAM_FREQS:
            d = np.abs(freqs - f0)
            peak = np.nonzero(d <= PEAK_HALF_WIDTH)[0]
            ref = np.nonzero((d > REF_INNER) & (d <= REF_OUTER))[0]
            if len(peak) == 0 or len(ref) < 8:
                raise MacroError(f"Sample rate {samplerate} Hz tidak didukung detektor.")
            self.bands.append((peak, ref))
        self.reset()

    def reset(self):
        self._buf = self.np.zeros(0, dtype=self.np.float32)
        self._hist = collections.deque(maxlen=WINDOW_FRAMES)
        self.last_ratios = (0.0,) * len(GLEAM_FREQS)

    def frame_ratios(self, frame):
        """(rasio dB, amplitudo puncak) per nada untuk satu frame sepanjang FRAME."""
        np = self.np
        mag = np.abs(np.fft.rfft(frame * self.window)) * self.scale
        out = []
        for peak, ref in self.bands:
            pk = float(mag[peak].max())
            med = float(np.median(mag[ref]))
            out.append((20.0 * math.log10((pk + 1e-12) / (med + 1e-12)), pk))
        return out

    def feed(self, samples):
        """Proses sampel baru. Return True kalau pada panggilan ini gleam
        (baru) terdeteksi."""
        np = self.np
        self._buf = np.concatenate((self._buf, np.asarray(samples, dtype=np.float32)))
        detected = False
        while len(self._buf) >= FRAME:
            r = self.frame_ratios(self._buf[:FRAME])
            self._buf = self._buf[HOP:]
            self.last_ratios = tuple(x[0] for x in r)
            hit = all(db >= RATIO_DB and pk >= MIN_PEAK for db, pk in r)
            self._hist.append(hit)
            if sum(self._hist) >= HITS_NEEDED:
                detected = True
                self._hist.clear()  # satu kejadian gleam = satu kabar
        return detected


class LoopbackListener:
    """Tangkap audio keluaran default di thread sendiri dan jalankan detektor.

    Pakai:  l = LoopbackListener(); l.start(); ...; l.gleam_since(t); l.stop()
    t = time.monotonic() pada saat yang dimaksud.

    Catatan WASAPI loopback: saat tidak ada suara sama sekali, Windows tidak
    mengirim data. Itu normal, bukan kerusakan.
    """

    def __init__(self, log=lambda msg: None):
        self.log = log
        self.error = None
        self.device_name = ""
        self.samplerate = 0
        self.frames_total = 0
        self._last_gleam = 0.0
        self._q = queue.Queue(maxsize=400)
        self._stop = threading.Event()
        self._pa = None
        self._stream = None
        self._worker = None
        self._detector = None

    # -- kontrol -------------------------------------------------------------
    def start(self):
        try:
            import pyaudiowpatch as pyaudio
        except ImportError:
            raise MacroError(
                "Library audio belum terinstall. Jalankan: pip install -r requirements.txt "
                "(butuh PyAudioWPatch, Windows)."
            )
        np = _np()
        try:
            self._pa = pyaudio.PyAudio()
            dev = self._pa.get_default_wasapi_loopback()
            channels = int(dev["maxInputChannels"])
            self.samplerate = int(dev["defaultSampleRate"])
            self.device_name = dev["name"]
            self._detector = GleamDetector(self.samplerate)

            def on_audio(in_data, frame_count, time_info, status):
                try:
                    self._q.put_nowait(in_data)
                except queue.Full:
                    pass  # worker ketinggalan: buang, jangan blokir PortAudio
                return (None, pyaudio.paContinue)

            self._stream = self._pa.open(
                format=pyaudio.paInt16,
                channels=channels,
                rate=self.samplerate,
                frames_per_buffer=1024,
                input=True,
                input_device_index=dev["index"],
                stream_callback=on_audio,
            )
        except MacroError:
            self.stop()
            raise
        except Exception as e:
            self.stop()
            raise MacroError(f"Gagal membuka audio loopback: {e!r}")

        self._channels = channels
        self._np = np
        self._worker = threading.Thread(target=self._work, daemon=True)
        self._worker.start()
        self.log(f"Audio: {self.device_name} ({self.samplerate} Hz, {channels} ch)")

    def stop(self):
        self._stop.set()
        if self._stream is not None:
            try:
                self._stream.stop_stream()
                self._stream.close()
            except Exception:
                pass
            self._stream = None
        if self._pa is not None:
            try:
                self._pa.terminate()
            except Exception:
                pass
            self._pa = None

    # -- status --------------------------------------------------------------
    def healthy(self):
        """Stream masih jalan dan thread analisis hidup."""
        try:
            return (
                self.error is None
                and self._worker is not None
                and self._worker.is_alive()
                and self._stream is not None
                and self._stream.is_active()
            )
        except Exception:
            return False

    def gleam_since(self, t):
        """True kalau suara gleam terdeteksi pada/setelah waktu monotonic t."""
        return self._last_gleam >= t

    # -- thread analisis ------------------------------------------------------
    def _work(self):
        np = self._np
        try:
            while not self._stop.is_set():
                try:
                    data = self._q.get(timeout=0.2)
                except queue.Empty:
                    continue
                x = np.frombuffer(data, dtype=np.int16).astype(np.float32) / 32768.0
                if self._channels > 1:
                    x = x[: len(x) - len(x) % self._channels]
                    x = x.reshape(-1, self._channels).mean(axis=1)
                self.frames_total += len(x)
                if self._detector.feed(x):
                    self._last_gleam = time.monotonic()
        except Exception as e:  # jangan mati diam-diam: healthy() jadi False
            self.error = repr(e)
