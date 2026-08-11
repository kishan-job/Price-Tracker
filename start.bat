@echo off
rem Double-click me on Windows to start PriceTracker (backend + frontend together).
cd /d "%~dp0"
python start.py
echo.
echo PriceTracker has stopped. Press any key to close this window.
pause >nul
