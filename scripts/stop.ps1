$ErrorActionPreference = 'Stop'
try {
    $Result = Invoke-RestMethod 'http://127.0.0.1:8765/api/shutdown' -Method Post -Headers @{'X-Voice-Studio'='local'} -TimeoutSec 5
    Write-Host $Result.message
} catch {
    Write-Host "Could not stop Voice Studio: $($_.Exception.Message)"
    Write-Host 'No unrelated processes were stopped. See data\server-error.log.'
    exit 1
}
