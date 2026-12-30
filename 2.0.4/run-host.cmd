@echo off
setlocal
rem Place minix.hdi beside this launcher or use the local build directory.
if "%~1"=="" goto usage
if not exist "%~f1\." goto usage
if not "%~4"=="" goto usage
set "MINIX_NAMES="
set "WRITABLE="
set "REMOUNT="
if "%VAEG_REMOUNT%"=="1" set "REMOUNT=--hostdrv-remount"
for %%O in ("%~2" "%~3") do (
    if /i "%%~O"=="--write" (
        set "WRITABLE=--hostdrv-write"
    ) else if /i "%%~O"=="--hostdrv-minix" (
        set "MINIX_NAMES=--hostdrv-minix"
    ) else if not "%%~O"=="" goto usage
)
if not defined VAEG if exist "%~dp0vaeg.exe" set "VAEG=%~dp0vaeg.exe"
if not defined VAEG set "VAEG=vaeg.exe"
if not defined VAEG_ROMS goto usage
set "BASE=%~dp0"
set "SEED=%BASE%build\host\minix.hdi"
if not exist "%SEED%" set "SEED=%BASE%minix.hdi"
if not exist "%SEED%" (
    echo Missing HOSTDRV build minix.hdi
    exit /b 1
)
for %%F in ("%SEED%") do set "DISK=%%~dpFhost-va2.hdi"
if not exist "%DISK%" (
    copy /b "%SEED%" "%DISK%" >nul || exit /b 1
)
if not exist "%DISK%.ini" (
    >"%DISK%.ini" echo [NekoProjectII]
    >>"%DISK%.ini" echo Main_RAM=640
    >>"%DISK%.ini" echo Main_RAM_Auto=true
    >>"%DISK%.ini" echo Boot_FixedDisk=true
    >>"%DISK%.ini" echo calendar=false
)
"%VAEG%" --model va2 --roms "%VAEG_ROMS%" --cfg "%DISK%.ini" --bkupmem "%DISK%.dat" --sasi1 "%DISK%" --sasi2 none --fdd1 none --fdd2 none --hostdrv-dir "%~f1" %WRITABLE% %REMOUNT% %MINIX_NAMES%
exit /b %errorlevel%
:usage
echo Set VAEG_ROMS and set VAEG to the path of vaeg.exe.
echo Usage: run-host.cmd local-NTFS-directory [--hostdrv-minix] [--write]
exit /b 2
