@echo off
title MacroClicker - Build Tool
color 0A
echo ============================================
echo   MacroClicker - Auto Build untuk Windows
echo ============================================
echo.

:: Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python tidak ditemukan!
    echo Silahkan install Python dari https://python.org
    echo Pastikan centang "Add Python to PATH" saat install.
    pause
    exit /b 1
)

echo [OK] Python ditemukan.
echo.
echo [1/3] Install dependencies...
python -m pip install pyautogui pynput keyboard pyinstaller --quiet --upgrade
if errorlevel 1 (
    echo [ERROR] Gagal install dependencies!
    pause
    exit /b 1
)
echo [OK] Dependencies terinstall.
echo.

echo [2/3] Build MacroClicker.exe...
python -m PyInstaller ^
    --onefile ^
    --noconsole ^
    --name MacroClicker ^
    --hidden-import keyboard ^
    --hidden-import pyautogui ^
    --hidden-import pynput ^
    --hidden-import pynput.keyboard._win32 ^
    --hidden-import pynput.mouse._win32 ^
    macro_clicker.py

if errorlevel 1 (
    echo [ERROR] Build gagal!
    pause
    exit /b 1
)

echo.
echo [3/3] Selesai!
echo ============================================
echo   MacroClicker.exe ada di folder: dist\
echo ============================================
echo.
echo Kamu bisa jalankan dist\MacroClicker.exe langsung.
echo Tidak perlu Python setelah ini.
echo.
pause
