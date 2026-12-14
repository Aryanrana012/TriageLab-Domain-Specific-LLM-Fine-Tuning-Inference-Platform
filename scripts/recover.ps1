param([string]$Dataset="$HOME\Downloads\llm_triage_dataset_recovered.zip",[string]$Notebook="$HOME\Downloads\llm-triage-recovered (1).ipynb")
Set-Location "$PSScriptRoot\.."
$env:PYTHONPATH="$PWD\backend"
.\.venv\Scripts\python.exe -m app.recovery $Dataset $Notebook
if ($LASTEXITCODE) { throw 'Could not verify recovery inputs' }
