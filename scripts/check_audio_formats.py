"""Validate real file conversions, upload formats and retained watermark signal."""
import json
import subprocess
from pathlib import Path
import httpx
import numpy as np
import soundfile as sf
import torch
import perth

ROOT=Path(__file__).resolve().parent.parent
source=ROOT/'data'/'samples'/'librispeech-1688-142285-0007.wav'
folder=ROOT/'data'/'smoke-formats'
folder.mkdir(exist_ok=True)
client=httpx.Client(base_url='http://127.0.0.1:8765',headers={'X-Voice-Studio':'local'},trust_env=False,timeout=120)
formats={'.mp3':['-c:a','libmp3lame'],'.m4a':['-c:a','aac'],'.flac':['-c:a','flac'],'.ogg':['-c:a','libvorbis'],'.webm':['-c:a','libopus']}
report={}
for extension,codec in formats.items():
    target=folder/('reference'+extension)
    subprocess.run(['ffmpeg','-v','error','-nostdin','-y','-i',str(source),*codec,str(target)],check=True)
    with target.open('rb') as audio:
        response=client.post('/api/references',files={'file':(target.name,audio)})
    response.raise_for_status()
    ref=response.json()
    assert 6.9<ref['duration']<7.3
    client.delete(f"/api/references/{ref['id']}").raise_for_status()
    report[extension]={'upload':'passed','duration':ref['duration']}
    target.unlink()
torch.set_num_threads(4)
watermarker=perth.PerthImplicitWatermarker()
with torch.inference_mode():
    for name in ['narration.wav','narration.mp3']:
        path=ROOT/'data'/'smoke-api'/name
        if path.suffix=='.mp3':
            decoded=folder/'export-decoded.wav'
            subprocess.run(['ffmpeg','-v','error','-y','-i',str(path),str(decoded)],check=True)
            audio,sr=sf.read(decoded,dtype='float32')
            decoded.unlink()
        else: audio,sr=sf.read(path,dtype='float32')
        signal=float(np.mean(watermarker.get_watermark(audio,sample_rate=sr,round=False)))
        report[name]={'perth_mean_detection_score':signal,'duration':len(audio)/sr}
(ROOT/'data'/'smoke-api'/'formats-report.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2))
