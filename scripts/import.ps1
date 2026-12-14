$ErrorActionPreference='Stop'
Set-Location "$PSScriptRoot\.."
$env:PYTHONPATH="$PWD\backend"
.\.venv\Scripts\python.exe -m app.artifacts @args
if ($LASTEXITCODE) { throw 'Import or verification failed' }
