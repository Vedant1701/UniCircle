@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
if exist ".venv\Scripts\python.exe" goto install
where py >nul 2>nul
if errorlevel 1 goto plain
py -3 -m venv .venv
if errorlevel 1 goto problem
goto install
:plain
python -m venv .venv
if errorlevel 1 goto problem
:install
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto problem
echo.
echo Open http://127.0.0.1:8080 when the server starts. Keep this window open.
echo Demo account: vedant@sppu.example   PRN: 20260001
echo The six-digit verification code will appear here after you request it.
echo.
".venv\Scripts\python.exe" demo.py %1
if errorlevel 1 goto problem
exit /b
:problem
echo Could not start UniCircle. Check Python 3.12, internet access and port 8080.
pause
exit /b 1
