@echo off
rem Opens Sunting in the browser. Close this window to stop it.
cd /d "%~dp0"
title Sunting
where python >nul 2>nul
if %errorlevel%==0 (
  python -m sunting serve
) else (
  py -3 -m sunting serve
)
if errorlevel 1 pause
