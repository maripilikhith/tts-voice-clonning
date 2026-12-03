param([ValidateSet('english','telugu')][string]$Task = 'english')
$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path $PSScriptRoot -Parent
Set-Location -LiteralPath $ProjectRoot
$Started = (Get-Process -Id $PID).StartTime.ToUniversalTime().ToString('o')
$LogPrefix = if ($Task -eq 'telugu') { 'setup-telugu' } else { 'setup' }
$SetupScript = if ($Task -eq 'telugu') { 'setup_telugu.ps1' } else { 'setup.ps1' }
$StatusPath = Join-Path $ProjectRoot "data\$LogPrefix-status.json"
Start-Transcript -Path (Join-Path $ProjectRoot "data\$LogPrefix.log") -Append | Out-Null
try {
    for ($Attempt = 1; $Attempt -le 20; $Attempt++) {
        try {
            @{pid=$PID;started=$Started;status='running';attempt=$Attempt} | ConvertTo-Json | Set-Content $StatusPath
            & (Join-Path $PSScriptRoot $SetupScript)
            @{pid=$PID;started=$Started;status='complete';finished=(Get-Date).ToUniversalTime().ToString('o')} | ConvertTo-Json | Set-Content $StatusPath
            Write-Host 'Background setup completed successfully. Run start.bat.'
            exit 0
        } catch {
            Write-Host "Attempt $Attempt failed: $($_.Exception.Message)"
            if ($Attempt -eq 20) { throw }
            Write-Host 'Retrying in 60 seconds; completed downloads are retained.'
            Start-Sleep -Seconds 60
        }
    }
} catch {
    @{pid=$PID;started=$Started;status='failed';error=$_.Exception.Message} | ConvertTo-Json | Set-Content $StatusPath
    exit 1
} finally { Stop-Transcript | Out-Null }
