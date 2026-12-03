import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from backend.engine import engine

print('Loading selected model for the setup health check...',flush=True)
engine.load()
print(f'Engine ready: {engine.device}, {engine.sample_rate} Hz, Perth watermark enabled.',flush=True)
engine.unload()
