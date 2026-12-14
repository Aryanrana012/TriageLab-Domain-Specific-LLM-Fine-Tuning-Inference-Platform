param([int]$Port=8000)
$ErrorActionPreference='Stop'
Set-Location "$PSScriptRoot\.."
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port $Port --no-access-log
