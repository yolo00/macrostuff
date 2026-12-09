"""Uji pengenal musik pada file audio (tanpa game, tanpa Windows).

    python music_check.py rekaman.wav [detik_layar_hitam]

Anggap rekaman dimulai saat lagu encounter mulai diputar (sama seperti game:
lagu mulai sekitar 1 detik sebelum layar hitam penuh). detik_layar_hitam =
detik di rekaman saat layar hitam penuh terdeteksi (default 1.0). Cetak hasil
pengenalan tiap 0,5 detik sejak data cukup, memakai potongan audio yang sama
seperti saat macro jalan. WAV 16-bit; ubah dulu kalau format lain:

    ffmpeg -i rekaman.mp4 -vn -ac 1 rekaman.wav
"""

import sys
import wave

import numpy as np

import audio


def read_wav(path):
    with wave.open(path, "rb") as w:
        if w.getsampwidth() != 2:
            raise SystemExit(f"{path}: harus WAV 16-bit")
        sr, ch = w.getframerate(), w.getnchannels()
        raw = w.readframes(w.getnframes())
    x = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if ch > 1:
        x = x[: len(x) - len(x) % ch].reshape(-1, ch).mean(axis=1)
    return sr, x


def check(path, t_black):
    sr, x = read_wav(path)
    mc = audio.MusicClassifier(sr)
    step = sr // 10
    next_print = t_black + 3.3
    print(f"{path}  ({len(x) / sr:.1f} dtk, {sr} Hz), layar hitam di {t_black:.1f} dtk")
    last = None
    for i in range(0, len(x), step):
        t = (i + step) / sr
        mc.feed(x[i : i + step], t)
        if t >= next_print:
            r = mc.classify(t_black)
            if r is not None:
                print(f"  t={t:5.1f}s  -> {r.label:8s} ({r.describe()}; margin {r.margin:.2f})")
                last = r
            next_print += 0.5
    if last is None:
        print("  audio terlalu pendek untuk memutuskan")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    check(sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 1.0)
