"""Buat assets/music_ref.json (referensi pengenal musik) dari file WAV lagu.

    python build_music_ref.py wild=wild.wav roam=roam.wav corrupt=corrupt.wav

Tiap lagu cukup WAV 16-bit (stereo/mono, sample rate apa pun). Yang disimpan
hanya fitur spektrum 48 pita untuk 20 detik pertama (bukan audionya), karena
tiap encounter memutar lagu dari awal. Nama (wild/roam/corrupt) dipakai
scripts/auto_encounter.py; nama lain diabaikan di sana.

Konversi dari format lain:  ffmpeg -i lagu.mp4 -vn lagu.wav
"""

import json
import os
import sys
import wave

import numpy as np

import audio

SECONDS = 20


def read_wav(path):
    with wave.open(path, "rb") as w:
        if w.getsampwidth() != 2:
            raise SystemExit(f"{path}: harus WAV 16-bit")
        sr, ch = w.getframerate(), w.getnchannels()
        raw = w.readframes(min(w.getnframes(), int(sr * SECONDS)))
    x = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if ch > 1:
        x = x[: len(x) - len(x) % ch].reshape(-1, ch).mean(axis=1)
    return sr, x


def main(args):
    pairs = []
    for a in args:
        name, _, path = a.partition("=")
        if not name or not path:
            raise SystemExit(__doc__)
        pairs.append((name, path))
    if len(pairs) < 2:
        raise SystemExit("Butuh minimal 2 lagu.")
    feats = {}
    for name, path in pairs:
        sr, x = read_wav(path)
        feats[name] = audio.MusicFeatures(sr).all_frames(x)
        print(f"{name}: {len(feats[name])} frame ({len(x) / sr:.1f} dtk, {sr} Hz)")
    gmean = np.concatenate(list(feats.values())).mean(axis=0)
    out = os.path.join(audio.ASSETS, audio.MUSIC_REF)
    # Teks (JSON), bukan biner, supaya patch git tetap aman walau baris barunya
    # berubah jadi CRLF di Windows.
    data = {
        "gmean": [round(float(v), 2) for v in gmean],
        "refs": {n: np.round(f.astype(np.float64), 2).tolist() for n, f in feats.items()},
    }
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, separators=(",", ":"))
    print(f"Tersimpan: {out} ({os.path.getsize(out) // 1024} KB)")


if __name__ == "__main__":
    main(sys.argv[1:])
