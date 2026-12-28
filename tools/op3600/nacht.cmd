@echo off
rem Lautstaerke: nacht.cmd test 3   Freigabe bis 09:20: nacht.cmd ok 3   Stopp: nacht.cmd aus
cd /d "%~dp0"
if "%1"=="test" (>NOISE_TEST echo %2) else if "%1"=="ok" (>NIGHT_CONFIRMED echo %2) else if "%1"=="aus" (>NOISE_TEST echo 0& >NIGHT_CONFIRMED echo 0) else type "%~f0"
