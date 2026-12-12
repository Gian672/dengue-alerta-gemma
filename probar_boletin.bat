@echo off
cd /d "%~dp0"
set PY=python
if exist ".venv\Scripts\python.exe" set PY=".venv\Scripts\python.exe"
if not exist ".venv\Scripts\python.exe" where py >nul 2>nul && set PY=py
set PYTHONIOENCODING=utf-8
echo Generando el boletin con Gemma (tarda 1-2 minutos)...
%PY% -m src.boletin --replay 2023-03-05
echo.
echo Listo. Puedes cerrar esta ventana.
pause
