$ErrorActionPreference = 'Stop'
Set-Location "$PSScriptRoot\.."
$ProgressPreference = 'SilentlyContinue'
$release = Invoke-RestMethod https://api.github.com/repos/ggml-org/llama.cpp/releases/tags/b13171
$asset = $release.assets | Where-Object name -eq 'llama-b13171-bin-win-cpu-x64.zip'
if ($asset.digest -notmatch '^sha256:[0-9a-f]{64}$') { throw 'Missing release digest' }
if (Test-Path runtime) { throw 'Runtime directory exists, inspect before installing' }
Invoke-WebRequest -UseBasicParsing $asset.browser_download_url -OutFile $asset.name
$hash = (Get-FileHash $asset.name).Hash
if ("sha256:$hash" -ne $asset.digest) { throw 'Digest mismatch' }
Write-Output $hash
Expand-Archive -LiteralPath $asset.name -DestinationPath runtime
.\runtime\llama-server.exe --version
