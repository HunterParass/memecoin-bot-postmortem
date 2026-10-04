@echo off
REM Starts memebot under its supervisor: it restarts the bot if it crashes or freezes,
REM and the bot pauses/resumes by itself when the internet drops.
REM Double-click to start by hand, or let install-autostart.ps1 run it at login.
title memebot
cd /d "%~dp0..\.."
if not exist ".venv\Scripts\python.exe" (
    echo Could not find .venv\Scripts\python.exe in %CD%
    echo Install first: see "Quickstart" in README.md
    pause
    exit /b 1
)
REM A .venv copied from another computer points at that computer's Python and fails here.
".venv\Scripts\python.exe" -c "import memebot" >nul 2>&1
if errorlevel 1 (
    echo The Python setup in %CD%\.venv does not work on this computer.
    echo Usually the ClaudeBot folder was copied from another PC: its .venv only works there.
    echo Make a new one, in Command Prompt:
    echo     cd /d "%CD%"
    echo     rmdir /s /q .venv
    echo     py -3.11 -m venv .venv
    echo     .venv\Scripts\activate
    echo     pip install -e ".[all,dev]"
    pause
    exit /b 1
)
".venv\Scripts\python.exe" -m memebot supervise
echo.
echo memebot has stopped. Logs are in the logs folder.
pause
