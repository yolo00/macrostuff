"""Daftar script macro. Untuk menambah script: buat modul baru dengan NAME,
DESCRIPTION, dan run(ctx), lalu daftarkan di ALL_SCRIPTS."""

from . import auto_encounter, heal

ALL_SCRIPTS = [heal, auto_encounter]
