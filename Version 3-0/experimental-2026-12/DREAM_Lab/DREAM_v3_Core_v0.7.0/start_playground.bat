@echo off
title DREAM v3 Governance Playground
cd /d "%~dp0"
echo Starting DREAM v3 Governance Playground...
python demo\server.py
if errorlevel 1 (
  echo.
  echo Python could not start the playground. Confirm Python 3.11 or newer is installed.
  pause
)
