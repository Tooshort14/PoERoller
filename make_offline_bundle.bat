@echo off
setlocal
cd /d "%~dp0"
echo ============================================================
echo  Making an OFFLINE copy that needs no library downloads
echo  (this computer needs internet once, to collect the libraries)
echo ============================================================

set PY=
py -3.12 --version >nul 2>nul && set PY=py -3.12
if "%PY%"=="" where py >nul 2>nul && set PY=py -3
if "%PY%"=="" where python >nul 2>nul && set PY=python
if "%PY%"=="" (
    echo.
    echo Python 3 was not found on this computer. Install it from https://www.python.org/downloads/
    pause
    exit /b 1
)
echo Using: %PY%
%PY% --version
echo (Python 3.12 gives the best result, because that is the version the launcher installs.)
echo.

if exist wheels rmdir /s /q wheels
%PY% -m pip wheel --wheel-dir wheels pyautogui pyperclip pynput pillow
if errorlevel 1 goto :fail

if exist _bundle rmdir /s /q _bundle
mkdir _bundle\MapChaosRoller
copy /y chaos_map_ui.py _bundle\MapChaosRoller\ >nul
copy /y poe1_*.py _bundle\MapChaosRoller\ >nul
copy /y Start_PoERoller.bat _bundle\MapChaosRoller\ >nul
copy /y Start-PoERoller.ps1 _bundle\MapChaosRoller\ >nul
copy /y README_FIRST.txt _bundle\MapChaosRoller\ >nul
xcopy /e /i /q wheels _bundle\MapChaosRoller\wheels >nul
powershell -NoProfile -Command "Compress-Archive -Path '_bundle\MapChaosRoller' -DestinationPath 'MapChaosRoller-offline.zip' -Force"
if errorlevel 1 goto :fail
rmdir /s /q _bundle

echo.
echo ============================================================
echo  Done. Send this file:  %~dp0MapChaosRoller-offline.zip
echo  It still downloads Python itself if the other computer has none.
echo ============================================================
pause
exit /b 0

:fail
echo.
echo That did not work. Scroll up to read the error message.
pause
exit /b 1
