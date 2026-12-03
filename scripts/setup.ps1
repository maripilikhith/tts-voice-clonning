$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path $PSScriptRoot -Parent
Set-Location -LiteralPath $ProjectRoot
New-Item -ItemType Directory -Force -Path '.runtime', 'data' | Out-Null
$env:UV_PYTHON_INSTALL_DIR = Join-Path $ProjectRoot '.runtime\python'
$env:UV_CACHE_DIR = Join-Path $ProjectRoot '.runtime\uv-cache'
$env:HF_HOME = Join-Path $ProjectRoot 'models\hub'
$env:HF_HUB_DOWNLOAD_TIMEOUT = '120'
$env:npm_config_cache = Join-Path $ProjectRoot '.runtime\npm-cache'

function Check-Exit([string]$Step) {
    if ($LASTEXITCODE -ne 0) { throw "$Step failed. Read the error above; see TROUBLESHOOTING.md." }
}

Write-Host 'Voice Studio | isolated local setup' -ForegroundColor Cyan
if (-not (Get-Command python -ErrorAction SilentlyContinue)) { throw 'Install Python 3.11 or later from python.org, including PATH, then rerun setup.' }
if (-not (Get-Command node -ErrorAction SilentlyContinue)) { throw 'Install Node.js 22 LTS or newer, then rerun setup.' }
python --version
node --version
$NodeMajor = [int]((& node -p 'parseInt(process.versions.node)') | Select-Object -Last 1)
if ($NodeMajor -lt 22) { throw 'Node.js 22 or newer is required.' }
if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue) -or -not (Get-Command ffprobe -ErrorAction SilentlyContinue)) { throw 'Install FFmpeg (including ffprobe), add its bin directory to PATH, and rerun setup. No system packages are installed automatically.' }
python scripts\verify_environment.py
Check-Exit 'Environment verification'

if (Get-Command uv -ErrorAction SilentlyContinue) {
    $UvExe = (Get-Command uv).Source
} else {
    Write-Host 'Installing the Python environment manager into .runtime only...'
    python -m pip install --target .runtime\bootstrap uv==0.7.13
    Check-Exit 'Local uv installation'
    $UvExe = Join-Path $ProjectRoot '.runtime\bootstrap\bin\uv.exe'
    if (-not (Test-Path $UvExe)) { $UvExe = Join-Path $ProjectRoot '.runtime\bootstrap\uv\uv.exe' }
}
if (-not (Test-Path '.venv\Scripts\python.exe')) {
    & $UvExe python install 3.11.11
    Check-Exit 'Python 3.11 download'
    & $UvExe venv --python 3.11.11 .venv
    Check-Exit 'Virtual environment creation'
}
Write-Host 'Installing Blackwell-compatible PyTorch 2.8 / CUDA 12.8 (large download)...'
& $UvExe pip install --python .venv\Scripts\python.exe torch==2.8.0 torchaudio==2.8.0 --index-url https://download.pytorch.org/whl/cu128
Check-Exit 'PyTorch installation'
& .venv\Scripts\python.exe scripts\verify_environment.py --torch --output data\environment.json
Check-Exit 'CUDA kernel verification'
& $UvExe pip install --python .venv\Scripts\python.exe -r requirements.txt -c requirements.lock.txt
Check-Exit 'Backend dependencies'
# Upstream 0.1.2 pins torch 2.6, which cannot serve this Blackwell GPU.
# Keep the tested CUDA 12.8 torch pair, and explicitly install all other dependencies.
& $UvExe pip install --python .venv\Scripts\python.exe --no-deps chatterbox-tts==0.1.2
Check-Exit 'Chatterbox installation'
& .venv\Scripts\python.exe scripts\download_model.py
Check-Exit 'Model download'
& .venv\Scripts\python.exe scripts\check_engine.py
Check-Exit 'Inference engine health check'
Push-Location frontend
try {
    npm.cmd ci --no-audit --no-fund
    Check-Exit 'Frontend dependencies'
    npm.cmd run build
    Check-Exit 'Frontend build'
} finally { Pop-Location }
Write-Host 'Setup complete. Run start.bat.' -ForegroundColor Green
