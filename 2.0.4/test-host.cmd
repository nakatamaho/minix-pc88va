@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not "%~1"=="" set "VAEG_ROMS=%~f1"
if not defined VAEG_ROMS (
    echo Usage: test-host.cmd "C:\VAEG\roms"
    exit /b 2
)
set "VAEG=%~dp0vaeg.exe"
if not exist "%VAEG%" exit /b 2
where py.exe >nul 2>&1
if errorlevel 1 goto python
py -3 test_host.py suite --hostdrv-minix
exit /b %errorlevel%
:python
python.exe test_host.py suite --hostdrv-minix
exit /b %errorlevel%
