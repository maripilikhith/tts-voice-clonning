import argparse
import json
import sys
import time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import soundfile as sf
from backend.engine import engine

parser = argparse.ArgumentParser()
parser.add_argument('reference', type=Path)
parser.add_argument('--output', type=Path, default=Path('data/smoke.wav'))
args = parser.parse_args()
start = time.monotonic()
print('Loading the local Chatterbox engine...', flush=True)
engine.load()
loaded = time.monotonic()
print(f'Loaded on {engine.device}. Generating actual speech...', flush=True)
audio = engine.generate('Welcome to Voice Studio. This is a real voice cloning test, generated entirely on this computer.', args.reference, {'expressiveness': 0.5, 'cfg_weight': 0.5}, 42)
args.output.parent.mkdir(exist_ok=True, parents=True)
sf.write(args.output, audio, engine.sample_rate, subtype='PCM_16')
report = {'device': engine.device, 'sample_rate': engine.sample_rate, 'duration': len(audio)/engine.sample_rate, 'load_seconds': loaded-start, 'inference_seconds': time.monotonic()-loaded, 'output': str(args.output.resolve()), 'speaker_similarity': 'Requires listening comparison; not automatically verified'}
if engine.device == 'cuda':
    import torch
    report['peak_vram_gb'] = torch.cuda.max_memory_allocated()/1024**3
args.output.with_suffix('.json').write_text(json.dumps(report, indent=2))
print(json.dumps(report, indent=2))
