"""Install the optional Volt engine without changing the existing Python environment.

Run with .venv/Scripts/python.exe scripts/setup_volt.py. Downloads are resumable;
the manifest is written only after all pinned files pass their SHA-256 checks.
"""
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import subprocess
import shutil
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / '.runtime' / 'volt'
DEST = ROOT / 'models' / 'volt'
REPO = 'openarcane/Volt-TTS'
REVISION = '57319e57c7dd9643e82e8021668c8e1aaec1187c'
PACKAGES = ['qwen-tts==0.1.1', 'transformers==4.57.3', 'tokenizers==0.22.1',
            'huggingface-hub==0.36.0', 'accelerate==1.12.0', 'sox==1.5.0',
            'onnxruntime==1.23.2', 'flatbuffers==25.9.23', 'coloredlogs==15.0.1',
            'humanfriendly==10.0']


def main():
    os.environ['HF_HUB_DISABLE_TELEMETRY'] = '1'
    os.environ['HF_HUB_DISABLE_SYMLINKS_WARNING'] = '1'
    os.environ['HF_HUB_DOWNLOAD_TIMEOUT'] = '120'
    os.environ['HF_HUB_DISABLE_XET'] = '1'
    os.environ.pop('HF_HUB_OFFLINE', None)
    os.environ.pop('TRANSFORMERS_OFFLINE', None)
    RUNTIME.mkdir(parents=True, exist_ok=True)
    DEST.mkdir(parents=True, exist_ok=True)
    uv = shutil.which('uv') or next((str(path) for path in [
        ROOT / '.runtime' / 'bootstrap' / 'bin' / 'uv.exe',
        ROOT / '.runtime' / 'bootstrap' / 'uv' / 'uv.exe'] if path.is_file()), None)
    if uv:
        installer = [uv, 'pip', 'install', '--python', sys.executable]
    else:
        installer = [sys.executable, '-m', 'pip', 'install', '--disable-pip-version-check']
    installed = {dist.metadata['Name'].lower().replace('_', '-'): dist.version
                 for dist in importlib.metadata.distributions(path=[str(RUNTIME)])}
    missing = [spec for spec in PACKAGES if installed.get(spec.split('==')[0]) != spec.split('==')[1]]
    if missing:
        subprocess.run([*installer, '--target', str(RUNTIME), '--upgrade', '--no-deps', *missing], check=True)
    sys.path.insert(0, str(RUNTIME))
    from huggingface_hub import HfApi, hf_hub_download
    info = HfApi().model_info(REPO, revision=REVISION, files_metadata=True)
    files = [f for f in info.siblings if f.rfilename.endswith(('.json', '.safetensors', '.txt', '.md'))
             and not f.rfilename.startswith(('samples/', 'speakers/'))]
    manifest = {'repo': REPO, 'revision': REVISION, 'license': 'Apache-2.0',
                'packages': PACKAGES, 'files': []}
    for item in files:
        force = False
        for attempt in range(8):
            try:
                print('Downloading / verifying ' + item.rfilename, flush=True)
                path = Path(hf_hub_download(REPO, item.rfilename, revision=REVISION, local_dir=DEST, force_download=force))
                with path.open('rb') as stream:
                    digest = hashlib.file_digest(stream, 'sha256').hexdigest()
                expected = item.lfs.sha256 if item.lfs else None
                if path.stat().st_size != item.size or (expected and digest != expected):
                    force = True
                    raise RuntimeError('Integrity check failed for ' + item.rfilename)
                manifest['files'].append({'name': item.rfilename, 'size': item.size, 'sha256': digest})
                break
            except Exception:
                if attempt == 7:
                    raise
                time.sleep(min(30, 2 ** attempt))
    (DEST / 'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    print('Volt model and isolated runtime installed successfully.', flush=True)


if __name__ == '__main__':
    main()
