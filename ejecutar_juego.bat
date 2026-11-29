@echo off
title HOLO-BRIDGE
cd /d "%~dp0"
python "main.py"
if errorlevel 1 (
    echo.
    echo No se pudo iniciar el juego.
    pause
)
