import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get('VOICE_STUDIO_DATA', ROOT / 'data')).resolve()
MODELS = ROOT / 'models' / 'chatterbox'
TELUGU_MODELS = ROOT / 'models' / 'chatterbox-telugu'
TELUGU_RUNTIME = ROOT / '.runtime' / 'chatterbox-multilingual-0.1.6'
for folder in (DATA, DATA / 'references', DATA / 'jobs', DATA / 'tmp'):
    folder.mkdir(parents=True, exist_ok=True)
os.environ.setdefault('HF_HOME', str(ROOT / 'models' / 'hub'))
os.environ.setdefault('HF_HUB_DISABLE_TELEMETRY', '1')
os.environ.setdefault('DO_NOT_TRACK', '1')
os.environ.setdefault('HF_HUB_DISABLE_SYMLINKS_WARNING', '1')
