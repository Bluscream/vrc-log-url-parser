# Check current port reservations in Windows

Write-Host "Current HTTP/HTTPS URL reservations:" -ForegroundColor Cyan
Write-Host ""
netsh http show urlacl
Write-Host ""
Write-Host "To reserve ports 80 and 443, run reserve_ports.ps1 as Administrator" -ForegroundColor Yellow
