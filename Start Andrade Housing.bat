@echo off
setlocal
title Andrade Housing - Local Server
cd /d "%~dp0"

echo ===================================================
echo   Starting Andrade Housing Local Server...
echo ===================================================
echo.

:: Prefer project virtual environment if available
if exist ".venv\Scripts\python.exe" (
    set "PYTHON_CMD=.venv\Scripts\python.exe"
) else (
    python --version >nul 2>&1
    if %ERRORLEVEL% equ 0 (
        set "PYTHON_CMD=python"
    ) else (
        py --version >nul 2>&1
        if %ERRORLEVEL% equ 0 (
            set "PYTHON_CMD=py"
        ) else (
            echo [ERROR] Python is not installed or not found in your PATH.
            echo Please download and install Python from https://www.python.org/
            echo.
            pause
            exit /b 1
        )
    )
)

:: Check that Flask is installed in the selected Python environment
"%PYTHON_CMD%" -c "import flask, flask_sqlalchemy" >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo [INFO] Installing required dependencies from requirements.txt...
    "%PYTHON_CMD%" -m pip install -r requirements.txt
    if %ERRORLEVEL% neq 0 (
        echo [ERROR] Failed to install dependencies.
        pause
        exit /b 1
    )
)

:: Open the browser shortly after starting the server
echo Opening browser to http://127.0.0.1:5000/ ...
start "" /b cmd /c "timeout /t 2 /nobreak >nul && start "" "http://127.0.0.1:5000/""
echo.

:: Start Flask server
echo Running: "%PYTHON_CMD%" app.py
"%PYTHON_CMD%" app.py
if %ERRORLEVEL% neq 0 (
    echo.
    echo [ERROR] The server failed to start or crashed.
    pause
)
