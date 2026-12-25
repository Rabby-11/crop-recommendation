@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo Creating the project environment...
  python -m venv .venv || goto :error
)

echo Installing or checking required packages...
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto :error

echo Starting the Bangladesh Crop Research System...
".venv\Scripts\python.exe" -m streamlit run app.py
goto :end

:error
echo.
echo The project could not start. Confirm that Python is installed and that this file is inside the project folder.
pause
exit /b 1

:end
endlocal
