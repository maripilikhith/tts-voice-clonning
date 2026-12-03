$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path $PSScriptRoot -Parent
Set-Location -LiteralPath $ProjectRoot
if (-not (Test-Path '.venv\Scripts\python.exe')) { throw 'Run setup.bat first, then setup-telugu.bat.' }
$env:HF_HOME = Join-Path $ProjectRoot 'models\hub'
$env:HF_HUB_DOWNLOAD_TIMEOUT = '120'
$env:HF_HUB_OFFLINE = '0'
$env:TRANSFORMERS_OFFLINE = '0'
$env:PYTHONUTF8 = '1'
$Download = Start-Process -FilePath (Join-Path $ProjectRoot '.venv\Scripts\python.exe') -ArgumentList 'scripts\download_telugu.py' -WorkingDirectory $ProjectRoot -WindowStyle Hidden -RedirectStandardOutput (Join-Path $ProjectRoot 'data\telugu-download.log') -RedirectStandardError (Join-Path $ProjectRoot 'data\telugu-download-error.log') -Wait -PassThru
if ($Download.ExitCode -ne 0) { throw 'Telugu download failed. See data\telugu-download-error.log; rerun setup-telugu.bat to resume.' }
Write-Host 'Telugu setup complete. Open Voice Studio and select Telugu.' -ForegroundColor Green
