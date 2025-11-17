#Requires -Version 5.1
<#
.SYNOPSIS
    Add or remove hosts file entries for domains found in worlds.json
    
.DESCRIPTION
    Extracts all domains from string and image URLs in worlds.json and
    adds/removes them from the Windows hosts file.
    
    If not run as administrator, it will only print the entry to stdout.
    
.PARAMETER Action
    Action to perform: 'add' or 'remove' (default: 'add')
    
.EXAMPLE
    .\update_hosts.ps1 -Action add
    Adds all domains to hosts file (requires admin)
    
.EXAMPLE
    .\update_hosts.ps1 -Action remove
    Removes all domains from hosts file (requires admin)
    
.EXAMPLE
    .\update_hosts.ps1
    Prints the hosts entry to stdout (no admin required)
#>

param(
    [Parameter(Mandatory = $false)]
    [ValidateSet('add', 'remove')]
    [string]$Action = 'add'
)

$ErrorActionPreference = "Stop"

# Check if running as administrator
function Test-Administrator {
    $currentUser = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = New-Object Security.Principal.WindowsPrincipal($currentUser)
    return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

# Extract domains from URLs
function Get-DomainsFromJson {
    param([string]$JsonFile)
    
    if (-not (Test-Path $JsonFile)) {
        Write-Error "File not found: $JsonFile"
        exit 1
    }
    
    try {
        $data = Get-Content $JsonFile -Raw | ConvertFrom-Json
    }
    catch {
        Write-Error "Failed to parse JSON file: $_"
        exit 1
    }
    
    $domains = [System.Collections.Generic.HashSet[string]]::new()
    
    # Expect list format
    if (-not ($data -is [Array])) {
        Write-Error "Expected list format, got $($data.GetType().Name)"
        exit 1
    }
    $worlds = $data
    
    foreach ($world in $worlds) {
        # Extract domains from strings
        $strings = $world.strings
        if ($strings -is [Array]) {
            foreach ($item in $strings) {
                if ($item -is [PSCustomObject] -and $item.url) {
                    $url = $item.url
                    if ($url) {
                        try {
                            $uri = [System.Uri]$url
                            if ($uri.Host) {
                                [void]$domains.Add($uri.Host)
                            }
                        }
                        catch {
                            # Skip invalid URLs
                        }
                    }
                }
            }
        }
        
        # Extract domains from images
        $images = $world.images
        if ($images -is [Array]) {
            foreach ($item in $images) {
                if ($item -is [PSCustomObject] -and $item.url) {
                    $url = $item.url
                    if ($url) {
                        try {
                            $uri = [System.Uri]$url
                            if ($uri.Host) {
                                [void]$domains.Add($uri.Host)
                            }
                        }
                        catch {
                            # Skip invalid URLs
                        }
                    }
                }
            }
        }
    }
    
    return $domains | Sort-Object
}

# Get hosts file path
$hostsPath = "$env:SystemRoot\System32\drivers\etc\hosts"

# Extract domains from JSON
$jsonFile = Join-Path $PSScriptRoot "worlds.json"
$domains = Get-DomainsFromJson -JsonFile $jsonFile

if ($domains.Count -eq 0) {
    Write-Warning "No domains found in $jsonFile"
    exit 0
}

# Create hosts entry
$hostsEntry = "127.0.0.1 " + ($domains -join " ")

# Check if running as administrator
$isAdmin = Test-Administrator

if (-not $isAdmin) {
    # Not admin - just print to stdout
    Write-Output $hostsEntry
    Write-Warning "Not running as administrator. Run with 'Run as Administrator' to modify hosts file."
    exit 0
}

# Running as admin - modify hosts file
Write-Host "Found $($domains.Count) unique domain(s)" -ForegroundColor Green
Write-Host "Action: $Action" -ForegroundColor Cyan

# Read current hosts file
$hostsContent = Get-Content $hostsPath -Raw
$hostsLines = Get-Content $hostsPath

# Create regex pattern to match our entry (allows for variations in spacing)
$domainPattern = ($domains | ForEach-Object { [regex]::Escape($_) }) -join '|'
$entryPattern = "^\s*127\.0\.0\.1\s+.*($domainPattern).*$"

if ($Action -eq 'add') {
    # Check if entry already exists
    $existingEntry = $hostsLines | Where-Object { $_ -match $entryPattern }
    
    if ($existingEntry) {
        Write-Host "Entry already exists in hosts file" -ForegroundColor Yellow
        Write-Host "Existing entry: $existingEntry" -ForegroundColor Gray
    }
    else {
        # Add new entry
        $newEntry = "# VRChat domains - Added by update_hosts.ps1`n$hostsEntry"
        
        # Append to hosts file
        Add-Content -Path $hostsPath -Value "`n$newEntry" -Encoding ASCII
        
        Write-Host "Added entry to hosts file:" -ForegroundColor Green
        Write-Host $hostsEntry -ForegroundColor White
    }
}
elseif ($Action -eq 'remove') {
    # Remove matching entries
    $newLines = $hostsLines | Where-Object { $_ -notmatch $entryPattern }
    
    # Also remove the comment line if it exists
    $newLines = $newLines | Where-Object { $_ -notmatch "^\s*#\s*VRChat domains.*update_hosts\.ps1" }
    
    if ($newLines.Count -eq $hostsLines.Count) {
        Write-Host "No matching entries found in hosts file" -ForegroundColor Yellow
    }
    else {
        # Write back to hosts file
        $newLines | Set-Content -Path $hostsPath -Encoding ASCII
        
        Write-Host "Removed entry from hosts file" -ForegroundColor Green
        Write-Host "Removed: $hostsEntry" -ForegroundColor Gray
    }
}

Write-Host "`nDone!" -ForegroundColor Green
