"""Buat assets/music_ref.json (referensi pengenal musik) dari file WAV lagu.

    python build_music_ref.py wild=wild.wav roam=roam.wav corrupt=corrupt.wav
    python build_music_ref.py --add wild2=lagu.mp3     (tambah ke referensi yang ada)

Tiap lagu cukup WAV 16-bit (stereo/mono, sample rate apa pun); file lain
(mp3, mp4, ...) otomatis dikonversi kalau ffmpeg ada di PATH. Yang disimpan
hanya fitur spektrum 48 pita untuk 20 detik pertama (bukan audionya), karena
tiap encounter memutar lagu dari awal. Nama roam/corrupt
menghentikan macro; nama lain (wild, wild2, ...) = encounter biasa.
--add menambah satu lagu ke assets/music_ref.json tanpa mengubah rata-rata
global (gmean) dan lagu lain, jadi tidak perlu semua WAV lagi.

Konversi dari format lain:  ffmpeg -i lagu.mp4 -vn lagu.wav
"""

import json
import os
import subprocess
import sys
import tempfile
import wave

import numpy as np

import audio

SECONDS = 20


def read_wav(path):
    if not path.lower().endswith(".wav"):
        tmp = os.path.join(tempfile.mkdtemp(), "x.wav")
        try:
            subprocess.run(
                ["ffmpeg", "-v", "error", "-y", "-i", path, "-t", str(SECONDS + 5),
                 "-vn", "-ac", "2", "-acodec", "pcm_s16le", tmp],
                check=True,
            )
        except (OSError, subprocess.CalledProcessError):
            raise SystemExit(f"{path}: gagal dikonversi, pasang ffmpeg atau beri WAV 16-bit")
        path = tmp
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
    add = "--add" in args
    args = [a for a in args if a != "--add"]
    pairs = []
    for a in args:
        name, _, path = a.partition("=")
        if not name or not path:
            raise SystemExit(__doc__)
        pairs.append((name, path))
    if len(pairs) < (1 if add else 2):
        raise SystemExit("Butuh minimal 2 lagu." if not add else __doc__)
    feats = {}
    for name, path in pairs:
        sr, x = read_wav(path)
        feats[name] = audio.MusicFeatures(sr).all_frames(x)
        print(f"{name}: {len(feats[name])} frame ({len(x) / sr:.1f} dtk, {sr} Hz)")
    out = os.path.join(audio.ASSETS, audio.MUSIC_REF)
    if add:
        with open(out, "r", encoding="utf-8") as f:
            old = json.load(f)
        data = old
        for n, f_ in feats.items():
            data["refs"][n] = np.round(f_.astype(np.float64), 2).tolist()
        with open(out, "w", encoding="utf-8", newline="\n") as f:
            json.dump(data, f, separators=(",", ":"))
        print(f"Tersimpan: {out} ({os.path.getsize(out) // 1024} KB), lagu: {', '.join(data['refs'])}")
        return
    gmean = np.concatenate(list(feats.values())).mean(axis=0)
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
