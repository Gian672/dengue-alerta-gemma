@echo off
cd /d "%~dp0"
echo Generando el boletin con Gemma (tarda 1-2 minutos)...
python -m src.boletin --replay 2023-03-05
echo.
echo Listo. Puedes cerrar esta ventana.
pause
