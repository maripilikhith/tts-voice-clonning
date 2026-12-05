param([switch]$NoBrowser)
$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path $PSScriptRoot -Parent
Set-Location -LiteralPath $ProjectRoot
if (-not (Test-Path '.venv\Scripts\python.exe') -or -not (Test-Path 'frontend\dist\index.html')) { throw 'Run setup.bat first.' }
New-Item -ItemType Directory -Force -Path 'data' | Out-Null
$Existing = $null
try { $Existing = Invoke-RestMethod 'http://127.0.0.1:8765/api/health' -TimeoutSec 2 } catch {}
if ($Existing -and ($Existing.application -eq 'voice-studio' -or $Existing.model -like 'chatterbox-*')) {
    Write-Host 'Voice Studio is already running.'
} else {
    $env:HF_HUB_OFFLINE = '1'
    $env:TRANSFORMERS_OFFLINE = '1'
    $env:HF_HUB_DISABLE_TELEMETRY = '1'
    $env:PYTHONUTF8 = '1'
    $Process = Start-Process -FilePath (Join-Path $ProjectRoot '.venv\Scripts\python.exe') -ArgumentList '-m','backend.serve' -WorkingDirectory $ProjectRoot -WindowStyle Hidden -RedirectStandardOutput (Join-Path $ProjectRoot 'data\server.log') -RedirectStandardError (Join-Path $ProjectRoot 'data\server-error.log') -PassThru
    @{pid=$Process.Id; started=$Process.StartTime.ToUniversalTime().ToString('o'); root=$ProjectRoot} | ConvertTo-Json | Set-Content 'data\server-process.json'
    $Ready = $false
    for ($Attempt = 0; $Attempt -lt 30; $Attempt++) {
        Start-Sleep -Milliseconds 1000
        try {
            $Response = Invoke-RestMethod 'http://127.0.0.1:8765/api/health' -TimeoutSec 2
            if ($Response.status -eq 'ok') { $Ready = $true; break }
        } catch {}
        if ($Process.HasExited) { break }
    }
    if (-not $Ready) { throw 'Voice Studio did not start. Check data\server-error.log.' }
}
Write-Host 'Voice Studio is ready at http://127.0.0.1:8765'
if (-not $NoBrowser) { Start-Process 'http://127.0.0.1:8765' }
