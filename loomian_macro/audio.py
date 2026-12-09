"""Deteksi suara dari audio game (WASAPI loopback = audio yang keluar dari
speaker/headphone default, tanpa mikrofon): suara gleam dan musik encounter
(wild / roam / corrupt).

Gleam (diukur dari rekaman Loomian Legacy, 48 kHz): dua nada murni yang
berbunyi bersamaan, ~2087 Hz dan ~8383 Hz, bertahan lebih dari 1 detik. Yang
dihitung rasio puncak terhadap sekitarnya (+-500 Hz), dirata-ratakan 3 frame
(nada murni stabil, musik tidak), jadi volume game tidak berpengaruh.

Musik: tiap encounter memutar lagu dari awal (fade-in, dimulai ~1 dtk sebelum
layar hitam penuh). Lagu dikenali dengan mencocokkan bentuk spektrum (48 pita
log-frekuensi, 10 frame/dtk) terhadap referensi di assets/music_ref.json,
hanya pada offset yang masuk akal (lagu mulai ~1 dtk sebelum layar hitam,
toleransi +-2,5 dtk). Fade-in dan chord pertama yang tak terdengar tidak jadi
masalah karena pencocokan baru mulai 0,8 dtk setelah layar hitam.

GleamDetector dan MusicClassifier murni numpy (bisa diuji dengan file audio:
gleam_check.py, music_check.py). LoopbackListener membungkus keduanya dengan
thread penangkap audio (pustaka PyAudioWPatch).
"""

import collections
import json
import math
import os
import queue
import threading
import time

from runner import MacroError

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
MUSIC_REF = "music_ref.json"

# --- gleam --------------------------------------------------------------------
GLEAM_FREQS = (2087.0, 8383.0)
PEAK_HALF_WIDTH = 30.0       # puncak dicari di f +- 30 Hz
REF_OUTER = 500.0            # pembanding: median spektrum f +- 500 Hz ...
REF_INNER = 90.0             # ... di luar f +- 90 Hz

FRAME = 4096                 # sampel per analisis (~85 ms pada 48 kHz)
HOP = 2048
AVG_FRAMES = 3               # rata-rata spektrum 3 frame terakhir sebelum dihitung

# Satu frame dianggap "gleam" kalau SEMUA nada punya rasio >= RATIO_DB dan
# amplitudo puncak >= MIN_PEAK (menahan derau saat hampir hening).
RATIO_DB = 12.0
MIN_PEAK = 1e-4              # amplitudo sinus, skala 0..1 (-80 dBFS)

# Gleam terdeteksi kalau >= HITS_NEEDED dari WINDOW_FRAMES frame terakhir "gleam".
HITS_NEEDED = 4
WINDOW_FRAMES = 8

# --- musik --------------------------------------------------------------------
MUSIC_FPS = 10               # frame fitur per detik
MUSIC_WIN_S = 0.19           # panjang jendela FFT (detik)
MUSIC_BANDS = 48             # pita log-frekuensi 100..6000 Hz
MUSIC_FMIN = 100.0
MUSIC_FMAX = 6000.0
MUSIC_FLOOR = 0.01           # log(m + FLOOR): tahan volume kecil

MUSIC_LEAD = 1.0             # lagu mulai ~1 dtk sebelum layar hitam penuh terdeteksi
MUSIC_TOL = 2.5              # toleransi offset (detik)
MUSIC_QUERY_DELAY = 0.8      # mulai pakai frame 0,8 dtk setelah layar hitam (lewat fade-in)
MUSIC_MIN_FRAMES = 25        # minimal 2,5 dtk audio untuk memutuskan
MUSIC_MAX_FRAMES = 40        # paling banyak 4 dtk terakhir
MUSIC_MIN_SCORE = 0.50       # skor minimal untuk dianggap "dikenali"
MUSIC_MIN_MARGIN = 0.25      # selisih minimal dengan lagu terbaik kedua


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
        bands = []
        for f0 in GLEAM_FREQS:
            d = np.abs(freqs - f0)
            peak = np.nonzero(d <= PEAK_HALF_WIDTH)[0]
            ref = np.nonzero((d > REF_INNER) & (d <= REF_OUTER))[0]
            if len(peak) == 0 or len(ref) < 8:
                raise MacroError(f"Sample rate {samplerate} Hz tidak didukung detektor.")
            bands.append((peak, ref))
        # Hanya simpan bin yang dipakai (hemat memori rata-rata).
        self.bins = np.unique(np.concatenate([b for pr in bands for b in pr]))
        self.pos = [
            (np.searchsorted(self.bins, p), np.searchsorted(self.bins, r))
            for p, r in bands
        ]
        self.reset()

    def reset(self):
        self._buf = self.np.zeros(0, dtype=self.np.float32)
        self._hist = collections.deque(maxlen=WINDOW_FRAMES)
        self._pows = collections.deque(maxlen=AVG_FRAMES)
        self.last_ratios = (0.0,) * len(GLEAM_FREQS)

    def frame_ratios(self, frame):
        """(rasio dB, amplitudo puncak) per nada untuk satu frame sepanjang FRAME,
        dihitung dari rata-rata AVG_FRAMES frame terakhir (termasuk frame ini)."""
        np = self.np
        mag = np.abs(np.fft.rfft(frame * self.window)) * self.scale
        self._pows.append(mag[self.bins] ** 2)
        avg = np.sqrt(np.mean(self._pows, axis=0))
        out = []
        for peak, ref in self.pos:
            pk = float(avg[peak].max())
            med = float(np.median(avg[ref]))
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


class MusicFeatures:
    """Fitur spektrum per frame (MUSIC_FPS frame/dtk) dari sampel mono float.
    Sama untuk referensi (build_music_ref.py) dan audio live."""

    def __init__(self, samplerate):
        np = _np()
        self.np = np
        sr = float(samplerate)
        self.hop = int(round(sr / MUSIC_FPS))
        self.n = int(round(sr * MUSIC_WIN_S))
        nfft = 1 << int(math.ceil(math.log2(self.n)))
        self.nfft = nfft
        self.window = np.hanning(self.n)
        f = np.fft.rfftfreq(nfft, 1.0 / sr)
        edges = np.geomspace(MUSIC_FMIN, MUSIC_FMAX, MUSIC_BANDS + 1)
        self.sel = (f >= MUSIC_FMIN) & (f < MUSIC_FMAX)
        idx = np.searchsorted(edges, f[self.sel], side="right") - 1
        self.idx = np.clip(idx, 0, MUSIC_BANDS - 1)
        self.cnt = np.maximum(np.bincount(self.idx, minlength=MUSIC_BANDS), 1)

    def frame(self, seg):
        """Fitur satu frame sepanjang self.n sampel -> vektor MUSIC_BANDS."""
        np = self.np
        m = np.abs(np.fft.rfft(seg * self.window, self.nfft))[self.sel]
        v = np.bincount(self.idx, weights=np.log(m + MUSIC_FLOOR), minlength=MUSIC_BANDS)
        return (v / self.cnt).astype(np.float32)

    def all_frames(self, x):
        """Semua frame dari array sampel -> (jumlah frame, MUSIC_BANDS)."""
        np = self.np
        count = (len(x) - self.n) // self.hop + 1
        if count <= 0:
            return np.zeros((0, MUSIC_BANDS), dtype=np.float32)
        return np.stack(
            [self.frame(x[i * self.hop : i * self.hop + self.n]) for i in range(count)]
        )


def prep_features(F, gmean):
    """Pusatkan (kurangi rata-rata global, lalu rata-rata per frame) dan
    normalisasi L2 per frame. Hasilnya dipakai untuk cosine similarity."""
    np = _np()
    F = F - gmean
    F = F - F.mean(axis=1, keepdims=True)
    return (F / (np.linalg.norm(F, axis=1, keepdims=True) + 1e-9)).astype(np.float32)


class MusicResult:
    def __init__(self, label, scores, margin, frames):
        self.label = label        # nama lagu referensi (wild/roam/corrupt) atau "unknown"
        self.scores = scores      # {nama: skor 0..1}
        self.margin = margin      # selisih terbaik - kedua
        self.frames = frames      # jumlah frame yang dipakai

    def describe(self):
        order = sorted(self.scores.items(), key=lambda kv: -kv[1])
        return ", ".join(f"{n} {s:.2f}" for n, s in order)


class MusicClassifier:
    """Kenali lagu encounter dari frame audio sejak layar hitam.

    feed(sampel, t) dipanggil terus-menerus (t = waktu monotonic saat sampel
    diterima); classify(t_enc) dipanggil dengan waktu layar hitam encounter.
    """

    def __init__(self, samplerate, ref_path=None):
        np = _np()
        self.np = np
        path = ref_path or os.path.join(ASSETS, MUSIC_REF)
        if not os.path.exists(path):
            raise MacroError(
                f"Referensi musik tidak ditemukan: assets/{MUSIC_REF}. "
                "Buat dengan build_music_ref.py (lihat README)."
            )
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        self.gmean = np.asarray(data["gmean"], dtype=np.float32)
        self.refs = {
            name: prep_features(np.asarray(frames, dtype=np.float32), self.gmean)
            for name, frames in data["refs"].items()
        }
        self.feat = MusicFeatures(samplerate)
        self._buf = np.zeros(0, dtype=np.float32)
        self._frames = collections.deque(maxlen=900)   # (t, vektor) ~ 90 dtk
        self._lock = threading.Lock()

    def feed(self, samples, t):
        np = self.np
        f = self.feat
        self._buf = np.concatenate((self._buf, np.asarray(samples, dtype=np.float32)))
        new = []
        while len(self._buf) >= f.n:
            new.append(f.frame(self._buf[: f.n]))
            self._buf = self._buf[f.hop :]
        if new:
            vecs = prep_features(np.stack(new), self.gmean)
            with self._lock:
                for v in vecs:
                    self._frames.append((t, v))

    def classify(self, t_enc):
        """MusicResult untuk encounter yang layar hitamnya terdeteksi pada
        t_enc, atau None kalau audio sejak t_enc belum cukup."""
        np = self.np
        with self._lock:
            frames = [fv for fv in self._frames if fv[0] >= t_enc + MUSIC_QUERY_DELAY]
        if len(frames) < MUSIC_MIN_FRAMES:
            return None
        frames = frames[-MUSIC_MAX_FRAMES:]
        q = np.stack([v for _, v in frames])
        length = len(q)
        expected = (frames[0][0] - t_enc) + MUSIC_LEAD   # offset lagu frame pertama
        scores = {}
        rows = np.arange(length)[:, None]
        for name, ref in self.refs.items():
            lo = max(0, int((expected - MUSIC_TOL) * MUSIC_FPS))
            hi = min(len(ref) - length, int((expected + MUSIC_TOL) * MUSIC_FPS))
            if hi < lo:
                scores[name] = -1.0
                continue
            sim = q @ ref.T                                   # length x T
            offs = np.arange(lo, hi + 1)[None, :]
            scores[name] = float(sim[rows, rows + offs].mean(axis=0).max())
        ranked = sorted(scores.items(), key=lambda kv: -kv[1])
        best, second = ranked[0], ranked[1][1] if len(ranked) > 1 else -1.0
        margin = best[1] - second
        if best[1] >= MUSIC_MIN_SCORE and margin >= MUSIC_MIN_MARGIN:
            label = best[0]
        else:
            label = "unknown"
        return MusicResult(label, scores, margin, length)


class LoopbackListener:
    """Tangkap audio keluaran default di thread sendiri dan jalankan detektor
    gleam (dan pengenal musik kalau music=True).

    Pakai:  l = LoopbackListener(); l.start(); ...; l.gleam_since(t);
            l.classify_music(t_enc); l.stop()
    t = time.monotonic() pada saat yang dimaksud.

    Catatan WASAPI loopback: saat tidak ada suara sama sekali, Windows tidak
    mengirim data. Itu normal, bukan kerusakan.
    """

    def __init__(self, log=lambda msg: None, music=True):
        self.log = log
        self.use_music = music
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
        self._music = None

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
            if self.use_music:
                self._music = MusicClassifier(self.samplerate)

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

    def classify_music(self, t_enc):
        """MusicResult (atau None kalau audio belum cukup / pengenal musik mati)."""
        if self._music is None:
            return None
        return self._music.classify(t_enc)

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
                now = time.monotonic()
                if self._detector.feed(x):
                    self._last_gleam = now
                if self._music is not None:
                    self._music.feed(x, now)
        except Exception as e:  # jangan mati diam-diam: healthy() jadi False
            self.error = repr(e)
