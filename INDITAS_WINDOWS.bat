@echo off
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (set "PY=python") else (set "PY=py -3")
if not exist ".venv\Scripts\python.exe" %PY% -m venv .venv
if errorlevel 1 goto error
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto error
".venv\Scripts\python.exe" -m streamlit run app.py
pause
exit /b
:error
echo Hiba: ellenorizd a Python telepitest es az internetkapcsolatot.
pause
