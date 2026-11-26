@echo off
REM Build TelecomServiceGrantTool.exe on Windows (local build).
REM Requires: Python 3.11+ installed from python.org (check "Add python
REM to PATH" during install). No token is baked into the .exe — Khaled
REM pastes it once on first run; it is stored encrypted with DPAPI.
REM The .exe is NOT code-signed (signing needs a paid certificate):
REM Windows SmartScreen may warn on first run; that is expected.
cd /d %~dp0
python -m pip install --upgrade pyinstaller
python -m pyinstaller --onefile --noconsole --name TelecomServiceGrantTool --clean grant_gui.py
echo.
echo Built: dist\TelecomServiceGrantTool.exe
pause
