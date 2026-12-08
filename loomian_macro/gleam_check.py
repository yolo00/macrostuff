"""Uji detektor gleam pada file audio (tanpa game, tanpa Windows).

    python gleam_check.py rekaman.wav [rekaman2.wav ...]

Cetak waktu tiap gleam yang terdeteksi plus rasio tertinggi tiap nada. Pakai
untuk mengecek sampel baru (musik encounter, roam, corrupt, gleam dari
YouTube). File harus WAV PCM 16-bit; ubah dulu kalau format lain, mis.:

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


def check(path):
    sr, x = read_wav(path)
    det = audio.GleamDetector(sr)
    events = []
    best = [-999.0] * len(audio.GLEAM_FREQS)
    for i in range(0, len(x), audio.HOP):  # umpan sepotong-sepotong seperti live
        if det.feed(x[i : i + audio.HOP]):
            events.append((i + audio.HOP) / sr)
        best = [max(b, r) for b, r in zip(best, det.last_ratios)]
    tones = ", ".join(
        f"{f:.0f} Hz: {b:.1f} dB" for f, b in zip(audio.GLEAM_FREQS, best)
    )
    print(f"{path}  ({len(x) / sr:.1f} dtk, {sr} Hz)")
    print(f"  rasio tertinggi -> {tones}  (ambang {audio.RATIO_DB:.0f} dB)")
    if events:
        print("  GLEAM terdeteksi di detik: " + ", ".join(f"{t:.2f}" for t in events))
    else:
        print("  tidak ada gleam")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    for p in sys.argv[1:]:
        check(p)
