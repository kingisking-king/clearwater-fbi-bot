@echo off
title FBI Bot (24/7)
cd /d "%~dp0"
set "PYTHONPATH=%~dp0lib"
:loop
echo [%date% %time%] Starting FBI bot...
"C:\Python314\python.exe" -m fbi.main >> bot_out.log 2>> bot_err.log
echo [%date% %time%] Bot stopped (code %errorlevel%). Restarting in 10 seconds...
timeout /t 10 /nobreak >nul
goto loop
