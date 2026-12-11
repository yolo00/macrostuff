"""Daftar script macro. Untuk menambah script: buat modul baru dengan NAME,
DESCRIPTION, dan run(ctx), lalu daftarkan di ALL_SCRIPTS."""

from . import auto_battle_ray, auto_encounter, auto_raid, heal

ALL_SCRIPTS = [auto_encounter, auto_battle_ray, auto_raid, heal]
