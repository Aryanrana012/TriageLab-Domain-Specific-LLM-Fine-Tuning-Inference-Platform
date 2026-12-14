$ErrorActionPreference = 'Stop'
Set-Location "$PSScriptRoot\.."
if (!(Test-Path .venv\Scripts\python.exe)) { python -m venv .venv }
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.lock
if ($LASTEXITCODE) { throw 'Python dependency failure' }
Push-Location frontend
try {
    npm.cmd ci
    if ($LASTEXITCODE) { throw 'npm dependency failure' }
    npm.cmd run build
    if ($LASTEXITCODE) { throw 'Production build failed' }
} finally { Pop-Location }
if (!(Test-Path runtime)) { & "$PSScriptRoot\runtime.ps1" }
