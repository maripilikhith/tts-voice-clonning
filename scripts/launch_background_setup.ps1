param([ValidateSet('english','telugu')][string]$Task = 'english')
$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path $PSScriptRoot -Parent
Set-Location -LiteralPath $ProjectRoot
New-Item -ItemType Directory -Force -Path 'data' | Out-Null
$Runner = Join-Path $PSScriptRoot 'background_setup.ps1'
$LogPrefix = if ($Task -eq 'telugu') { 'setup-telugu' } else { 'setup' }
$StatusPath = Join-Path $ProjectRoot "data\$LogPrefix-status.json"
if (Test-Path $StatusPath) {
    $Previous = Get-Content $StatusPath -Raw | ConvertFrom-Json
    $Running = Get-Process -Id $Previous.pid -ErrorAction SilentlyContinue
    if ($Running -and $Previous.status -eq 'running' -and $Running.StartTime.ToUniversalTime().ToString('o') -eq $Previous.started) {
        Write-Host "Background setup is already running. See data\$LogPrefix.log."
        exit 0
    }
}
$Process = Start-Process -FilePath 'powershell.exe' -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-File',('"{0}"' -f $Runner),'-Task',$Task -WorkingDirectory $ProjectRoot -WindowStyle Hidden -PassThru
@{pid=$Process.Id;status='running';started=$Process.StartTime.ToUniversalTime().ToString('o')} | ConvertTo-Json | Set-Content $StatusPath
Write-Host 'Setup is running independently of Codex. Keep Windows awake and connected.'
Write-Host "Progress: data\$LogPrefix.log | Status: data\$LogPrefix-status.json"
