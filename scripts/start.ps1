param([int]$Port=8000)
$ErrorActionPreference='Stop'
if (!(Test-Path "$PSScriptRoot\..\frontend\dist\index.html")) { & "$PSScriptRoot\setup.ps1" }
Write-Host "Open http://127.0.0.1:$Port"
& "$PSScriptRoot\backend.ps1" -Port $Port
