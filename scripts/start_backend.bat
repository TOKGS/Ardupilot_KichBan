@echo off
REM ============================================================
REM DRONEEXE - Start Backend Server
REM ============================================================

echo =============================================
echo   DRONEEXE - Starting Backend Server
echo =============================================
echo.

cd /d "%~dp0\.."

REM Check if venv exists
if not exist ".venv\Scripts\python.exe" (
    echo [*] Creating virtual environment with Python 3.12...
    uv venv --python 3.12 .venv
    echo [*] Installing dependencies...
    uv pip install -r backend\requirements.txt
)

echo.
echo [*] Starting DRONEEXE Backend on http://localhost:8000
echo [*] API Docs: http://localhost:8000/docs
echo [*] Press Ctrl+C to stop
echo.

.venv\Scripts\python.exe -m uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload

pause
