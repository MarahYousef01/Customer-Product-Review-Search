@echo off
setlocal EnableExtensions EnableDelayedExpansion

REM ============================================================================
REM  Customer Product Review Search - Windows One-Click Launcher
REM  Starts the local FastAPI web application and opens it in your browser.
REM ============================================================================

title Customer Product Review Search

REM 1. Always run from the repository root (directory containing this script)
cd /d "%~dp0"

echo.
echo ============================================================================
echo   Customer Product Review Search - Local Server Launcher
echo ============================================================================
echo   Project folder: %CD%
echo.

REM 2. Check existing .venv or locate Python 3.9+ to create .venv
set "VENV_PYTHON=%CD%\.venv\Scripts\python.exe"
set "VENV_READY=0"
if exist "%VENV_PYTHON%" "%VENV_PYTHON%" -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 9) else 1)" >nul 2>&1
if exist "%VENV_PYTHON%" if not errorlevel 1 set "VENV_READY=1"

if "%VENV_READY%"=="1" echo [OK] Using existing virtual environment.

set "SYS_PYTHON="
if "%VENV_READY%"=="0" where python >nul 2>&1
if "%VENV_READY%"=="0" if not errorlevel 1 python -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 9) else 1)" >nul 2>&1
if "%VENV_READY%"=="0" if not errorlevel 1 set "SYS_PYTHON=python"

if "%VENV_READY%"=="0" if not defined SYS_PYTHON where py >nul 2>&1
if "%VENV_READY%"=="0" if not defined SYS_PYTHON if not errorlevel 1 py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 9) else 1)" >nul 2>&1
if "%VENV_READY%"=="0" if not defined SYS_PYTHON if not errorlevel 1 set "SYS_PYTHON=py -3"

if "%VENV_READY%"=="0" if not defined SYS_PYTHON (
    echo [ERROR] Python 3.9 or newer was not found on this computer.
    echo         Please install Python from https://www.python.org/downloads/
    echo         and check "Add python.exe to PATH" during installation.
    echo.
    pause
    exit /b 1
)

if "%VENV_READY%"=="0" echo [1/4] Creating virtual environment...
if "%VENV_READY%"=="0" %SYS_PYTHON% -m venv .venv
if "%VENV_READY%"=="0" if errorlevel 1 (
    echo [ERROR] Failed to create the .venv virtual environment.
    echo.
    pause
    exit /b 1
)
if "%VENV_READY%"=="0" echo [OK] Virtual environment created.

REM 3. Verify requirements.txt and install dependencies only when needed
if not exist "requirements.txt" (
    echo [ERROR] requirements.txt is missing from the repository root.
    echo.
    pause
    exit /b 1
)

set "DEPS_OK=0"
"%VENV_PYTHON%" -c "import hashlib, importlib.util, pathlib; req = hashlib.sha256(pathlib.Path('requirements.txt').read_bytes()).hexdigest(); stamp = pathlib.Path('.venv/.requirements_sha256'); have = all(importlib.util.find_spec(p) is not None for p in ('fastapi','uvicorn','pandas','nltk','sklearn','certifi')); stale = stamp.exists() and (stamp.read_text(encoding='utf-8').strip() not in (req,)); (have and not stale and not stamp.exists()) and stamp.write_text(req, encoding='utf-8'); raise SystemExit(0 if (have and not stale) else 1)" >nul 2>&1
if not errorlevel 1 set "DEPS_OK=1"

if "%DEPS_OK%"=="1" echo [OK] Dependencies are already up to date.
if "%DEPS_OK%"=="0" echo [2/4] Installing required Python packages from requirements.txt...
if "%DEPS_OK%"=="0" "%VENV_PYTHON%" -m pip install --disable-pip-version-check -r requirements.txt
if "%DEPS_OK%"=="0" if errorlevel 1 (
    echo [ERROR] Failed to install dependencies from requirements.txt.
    echo         Check your internet connection and try running run.bat again.
    echo.
    pause
    exit /b 1
)
if "%DEPS_OK%"=="0" "%VENV_PYTHON%" -c "import hashlib, pathlib; pathlib.Path('.venv/.requirements_sha256').write_text(hashlib.sha256(pathlib.Path('requirements.txt').read_bytes()).hexdigest(), encoding='utf-8')"
if "%DEPS_OK%"=="0" echo [OK] Dependencies installed.

REM 4. Verify required dataset, web, and evaluation files exist
echo [3/4] Checking required dataset and evaluation files...
set "MISSING_FILES=0"

for %%F in (
    "app.py"
    "web\index.html"
    "data\processed\documents.csv"
    "src\evaluation\queries.csv"
    "src\evaluation\step1_judgments_reviewed.csv"
    "src\evaluation\reformulated_queries.csv"
    "src\evaluation\comparison_results.csv"
    "src\evaluation\comparison_metrics.csv"
    "src\evaluation\synonym_queries.csv"
    "src\evaluation\synonym_extended_results.csv"
    "src\evaluation\synonym_extended_metrics.csv"
    "src\evaluation\synonym_unjudged_review.csv"
) do (
    if not exist %%F (
        echo [MISSING] %%~F
        set "MISSING_FILES=1"
    )
)

if "!MISSING_FILES!"=="1" (
    echo.
    echo [ERROR] One or more required dataset or evaluation files are missing.
    echo         See README.md for dataset setup and regeneration instructions.
    echo.
    pause
    exit /b 1
)

if not exist "data\processed\positional_index.json" (
    echo [INFO] positional_index.json not found - it will be built automatically on first startup.
)

echo [OK] All required files verified.

REM 5. Select port 8000 if available, otherwise pick an available alternative port
set "PORT_TMP=%TEMP%\cprs_port_%RANDOM%.txt"
"%VENV_PYTHON%" -c "import socket; s_ok = lambda p: (lambda s: (lambda r: (s.close(), r)[1])(not (s.connect_ex(('127.0.0.1', p)) == 0)))(socket.socket()); print(next((p for p in range(8000, 8021) if s_ok(p)), ''))" > "%PORT_TMP%" 2>nul
set "APP_PORT="
if exist "%PORT_TMP%" (
    set /p APP_PORT=<"%PORT_TMP%"
    del /q "%PORT_TMP%" >nul 2>&1
)

if not defined APP_PORT (
    echo [ERROR] Could not find an available local port between 8000 and 8020.
    echo         Close other local servers and try again.
    echo.
    pause
    exit /b 1
)

if not "%APP_PORT%"=="8000" (
    echo [INFO] Port 8000 is already in use. Using available port %APP_PORT% instead.
)

set "APP_URL=http://127.0.0.1:%APP_PORT%"

echo.
echo [4/4] Starting Customer Product Review Search at %APP_URL%
echo       Your default browser will open automatically once the server is ready.
echo       Keep this window open while using the app. Press Ctrl+C to stop.
echo.

REM 6. Launch background readiness watcher that opens the browser only after HTTP 200
if /i not "%CPRS_NO_BROWSER%"=="1" start "" /b "%VENV_PYTHON%" -c "import time, urllib.request, webbrowser; url = '%APP_URL%/'; exec('for _ in range(120):\n try:\n  with urllib.request.urlopen(url, timeout=1) as r:\n   if r.status == 200:\n    webbrowser.open(url)\n    break\n except Exception:\n  time.sleep(0.5)')"

REM 7. Start FastAPI in the foreground so logs stay visible
"%VENV_PYTHON%" -m uvicorn app:app --host 127.0.0.1 --port %APP_PORT%
set "EXIT_CODE=%ERRORLEVEL%"

echo.
if not "%EXIT_CODE%"=="0" (
    echo [ERROR] The server exited unexpectedly. Exit code: %EXIT_CODE%
    echo.
    pause
    exit /b 1
)

echo Server stopped.
pause
exit /b 0
