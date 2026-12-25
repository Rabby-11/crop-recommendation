@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo Run RUN_APP.bat once to create the environment.
  pause
  exit /b 1
)

".venv\Scripts\python.exe" -m unittest discover -s tests -v
pause
endlocal
