@echo off
cd /d "%~dp0"
set PY=python
if exist ".venv\Scripts\python.exe" set PY=".venv\Scripts\python.exe"
if not exist ".venv\Scripts\python.exe" where py >nul 2>nul && set PY=py
set PYTHONIOENCODING=utf-8
echo Abriendo Vigia Dengue en http://localhost:8501
%PY% -m streamlit run app/dashboard.py --server.port 8501
pause
