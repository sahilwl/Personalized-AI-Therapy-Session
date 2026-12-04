@echo off
rem Double-click to start the app. Uses the Windows "py" launcher if it exists, otherwise "python".
cd /d "%~dp0"
start "" cmd /c "timeout /t 3 /nobreak >nul & start http://localhost:8000"
where py >nul 2>nul
if %errorlevel%==0 (
  py -3 -m src.app.server
) else (
  python -m src.app.server
)
pause
