# Reserve ports 80 and 443 for user mode in Windows
# This allows binding to these ports without administrator privileges
# Note: This script itself requires administrator privileges to run

Write-Host "Reserving ports 80 and 443 for user mode..." -ForegroundColor Cyan
Write-Host ""

# Check if running as administrator
$isAdmin = ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) {
    Write-Host "[WARNING] This script requires administrator privileges!" -ForegroundColor Yellow
    Write-Host "Please run PowerShell as Administrator and try again." -ForegroundColor Yellow
    Write-Host ""
    Write-Host "To run as admin: Right-click PowerShell -> Run as Administrator" -ForegroundColor Yellow
    pause
    exit 1
}

$username = $env:USERNAME

# Reserve HTTP port 80
Write-Host "Reserving HTTP port 80..." -ForegroundColor Yellow
try {
    $result = netsh http add urlacl url=http://+:80/ user=$username 2>&1
    if ($LASTEXITCODE -eq 0) {
        Write-Host "[OK] HTTP port 80 reserved successfully for $username" -ForegroundColor Green
    }
    else {
        if ($result -match "already exists") {
            Write-Host "[INFO] HTTP port 80 is already reserved" -ForegroundColor Cyan
        }
        else {
            Write-Host "[ERROR] Failed to reserve HTTP port 80" -ForegroundColor Red
            Write-Host $result -ForegroundColor Red
        }
    }
}
catch {
    Write-Host "[ERROR] Exception: $_" -ForegroundColor Red
}
Write-Host ""

# Reserve HTTPS port 443
Write-Host "Reserving HTTPS port 443..." -ForegroundColor Yellow
try {
    $result = netsh http add urlacl url=https://+:443/ user=$username 2>&1
    if ($LASTEXITCODE -eq 0) {
        Write-Host "[OK] HTTPS port 443 reserved successfully for $username" -ForegroundColor Green
    }
    else {
        if ($result -match "already exists") {
            Write-Host "[INFO] HTTPS port 443 is already reserved" -ForegroundColor Cyan
        }
        else {
            Write-Host "[ERROR] Failed to reserve HTTPS port 443" -ForegroundColor Red
            Write-Host $result -ForegroundColor Red
        }
    }
}
catch {
    Write-Host "[ERROR] Exception: $_" -ForegroundColor Red
}
Write-Host ""

Write-Host "Done!" -ForegroundColor Green
Write-Host ""
Write-Host "To check reserved URLs, run: netsh http show urlacl" -ForegroundColor Cyan
Write-Host "To remove reservations, run:" -ForegroundColor Cyan
Write-Host "  netsh http delete urlacl url=http://+:80/" -ForegroundColor Cyan
Write-Host "  netsh http delete urlacl url=https://+:443/" -ForegroundColor Cyan
Write-Host ""
pause
