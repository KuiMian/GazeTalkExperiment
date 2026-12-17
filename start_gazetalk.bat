@echo off
title GazeTalk

REM ── PASTE YOUR API KEY BELOW ──────────────────────────────────────────────
set ANTHROPIC_API_KEY=YOUR_KEY_HERE

REM ── GO TO THE GAZETALK FOLDER ─────────────────────────────────────────────
cd /d "C:\Users\etaal\OneDrive - Danmarks Tekniske Universitet\Postdoc Files (Aphasia Rehabilitation)\GazeTalk prototype"

REM ── START THE SERVER ──────────────────────────────────────────────────────
echo Starting GazeTalk...
start "GazeTalk Server" cmd /k python server.py

REM ── WAIT 3 SECONDS THEN OPEN BROWSER ─────────────────────────────────────
timeout /t 3 /nobreak >nul
start "" "http://localhost:3000"

echo GazeTalk is running at http://localhost:3000
echo Close the GazeTalk Server window to stop.
pause
