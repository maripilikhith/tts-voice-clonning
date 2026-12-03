"""Pinned, resumable Telugu download; never changes the English installation."""
import hashlib
import json
import os
import sys
import urllib.request
import zipfile
from pathlib import Path

# HTTP range downloads are resumable and avoid Xet transfer stalls on Windows.
os.environ['HF_HUB_DISABLE_XET'] = '1'
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from backend.config import ROOT, TELUGU_MODELS, TELUGU_RUNTIME
from huggingface_hub import hf_hub_download

REPOSITORY = 'shankarpandala/chatterbox-telugu'
REVISION = 'd4341468c1738ea669ef096baccecc68cc8ba9f3'
WHEEL_URL = 'https://files.pythonhosted.org/packages/37/b3/c3ec90ea861aa551381e147cbb1d3894b95112b2f2e759a58bc28f4b8511/chatterbox_tts-0.1.6-py3-none-any.whl'
WHEEL_SHA256 = 'c7a4da2a56b41f5d85b7a5dc299a21610ee7f381f0c72ac886be8f2703ad2803'
FILES = ['config.json', 'grapheme_mtl_merged_expanded_v1.json', 'README.md', 've.pt', 't3_mtl_te.safetensors', 's3gen.pt']
HASHES = {
    've.pt': '4b16d836bc598509860f6fa068165a8bb5e9ac84f05582dfcf278a5a372879f1',
    't3_mtl_te.safetensors': '9f2065c55a098c2714486a47ad8f848cb1da969e5cb283330765a46f6c007da9',
    's3gen.pt': '9b9ff07e60b20c136e2b1b3d7563a24604e8d2c4c267888d1ee929dd0151d2a3',
}


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()



def main():
    wheel = ROOT / '.runtime' / 'chatterbox_tts-0.1.6-py3-none-any.whl'
    wheel.parent.mkdir(parents=True, exist_ok=True)
    if not wheel.exists() or digest(wheel) != WHEEL_SHA256:
        print('Downloading isolated multilingual runtime (English stays on 0.1.2).', flush=True)
        partial = wheel.with_suffix('.partial')
        urllib.request.urlretrieve(WHEEL_URL, partial)
        if digest(partial) != WHEEL_SHA256:
            raise RuntimeError('Multilingual runtime checksum mismatch.')
        partial.replace(wheel)
    with zipfile.ZipFile(wheel) as archive:
        root = TELUGU_RUNTIME.resolve()
        for member in archive.infolist():
            if not (root / member.filename).resolve().is_relative_to(root):
                raise RuntimeError('Unsafe wheel path.')
        archive.extractall(root)
    TELUGU_MODELS.mkdir(parents=True, exist_ok=True)
    for index, filename in enumerate(FILES, 1):
        print(f'[{index}/{len(FILES)}] {filename}', flush=True)
        hf_hub_download(REPOSITORY, filename, revision=REVISION, local_dir=TELUGU_MODELS)
        if filename in HASHES and digest(TELUGU_MODELS / filename) != HASHES[filename]:
            raise RuntimeError(f'Checksum mismatch for {filename}. Remove this file and rerun setup-telugu.bat.')
    manifest = {'repository': REPOSITORY, 'revision': REVISION, 'license': 'CC-BY-4.0 (Telugu adaptation), MIT (base acoustic weights)', 'files': FILES, 'sha256': HASHES, 'runtime': 'chatterbox-tts==0.1.6', 'runtime_sha256': WHEEL_SHA256}
    temporary = TELUGU_MODELS / 'manifest.partial.json'
    temporary.write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    temporary.replace(TELUGU_MODELS / 'manifest.json')
    print('Telugu model and isolated runtime are ready. English files were retained.', flush=True)


if __name__ == '__main__':
    main()
