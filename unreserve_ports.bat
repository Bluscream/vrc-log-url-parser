@echo off
REM Remove reservations for ports 80 and 443
REM Note: This script requires administrator privileges to run

echo Removing port reservations...
echo.

REM Remove HTTP port 80 reservation
echo Removing HTTP port 80 reservation...
netsh http delete urlacl url=http://+:80/
if %ERRORLEVEL% EQU 0 (
    echo [OK] HTTP port 80 reservation removed
) else (
    echo [INFO] HTTP port 80 reservation not found or already removed
)
echo.

REM Remove HTTPS port 443 reservation
echo Removing HTTPS port 443 reservation...
netsh http delete urlacl url=https://+:443/
if %ERRORLEVEL% EQU 0 (
    echo [OK] HTTPS port 443 reservation removed
) else (
    echo [INFO] HTTPS port 443 reservation not found or already removed
)
echo.

echo Done!
pause
