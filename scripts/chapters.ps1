param([string]$Folder="$HOME\Downloads")
Set-Location "$PSScriptRoot\.."
$env:PYTHONPATH="$PWD\backend"
.\.venv\Scripts\python.exe -m app.chapters $Folder
if ($LASTEXITCODE) { throw 'Archive verification failed' }
