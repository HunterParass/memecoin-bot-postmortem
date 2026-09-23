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
".venv\Scripts\python.exe" -m memebot supervise
echo.
echo memebot has stopped. Logs are in the logs folder.
pause
