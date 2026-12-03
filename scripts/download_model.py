"""Download only the English model. Freeze the upstream revision on first setup."""
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from backend.config import MODELS
from huggingface_hub import HfApi, hf_hub_download

MODELS.mkdir(parents=True, exist_ok=True)
manifest = MODELS / 'manifest.json'
if manifest.exists():
    revision = json.loads(manifest.read_text())['revision']
else:
    revision = HfApi().model_info('ResembleAI/chatterbox').sha
files = ['ve.safetensors', 't3_cfg.safetensors', 's3gen.safetensors', 'tokenizer.json', 'README.md']
for i, filename in enumerate(files, 1):
    print(f'[{i}/{len(files)}] Downloading {filename} at {revision}', flush=True)
    hf_hub_download('ResembleAI/chatterbox', filename, revision=revision, local_dir=MODELS)
manifest.write_text(json.dumps({'repository': 'ResembleAI/chatterbox', 'revision': revision, 'license': 'MIT', 'files': files}, indent=2))
print('Selected English model downloaded. No multilingual or Turbo weights downloaded.')
