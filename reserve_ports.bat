@echo off
REM Reserve ports 80 and 443 for user mode in Windows
REM This allows binding to these ports without administrator privileges
REM Note: This script itself requires administrator privileges to run

echo Reserving ports 80 and 443 for user mode...
echo.

REM Reserve HTTP port 80
echo Reserving HTTP port 80...
netsh http add urlacl url=http://+:80/ user=%USERNAME%
if %ERRORLEVEL% EQU 0 (
    echo [OK] HTTP port 80 reserved successfully
) else (
    echo [ERROR] Failed to reserve HTTP port 80
    echo This might already be reserved or you need administrator privileges
)
echo.

REM Reserve HTTPS port 443
echo Reserving HTTPS port 443...
netsh http add urlacl url=https://+:443/ user=%USERNAME%
if %ERRORLEVEL% EQU 0 (
    echo [OK] HTTPS port 443 reserved successfully
) else (
    echo [ERROR] Failed to reserve HTTPS port 443
    echo This might already be reserved or you need administrator privileges
)
echo.

echo Done!
echo.
echo To check reserved URLs, run: netsh http show urlacl
echo To remove reservations, run: netsh http delete urlacl url=http://+:80/
echo                              netsh http delete urlacl url=https://+:443/
pause
