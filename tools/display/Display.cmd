@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
for %%P in ("%~dp0..\..\.venv\Scripts\python.exe" "python.exe" "py.exe") do (
    "%%~P" -B -c "import sys,PIL; assert sys.version_info >= (3,10)" >nul 2>&1
    if not errorlevel 1 (
        "%%~P" -B studio.py %*
        if errorlevel 1 pause
        exit /b
    )
)
echo Install Python 3.10+ and Pillow, then run Display.cmd again.
pause
