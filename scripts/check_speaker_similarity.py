"""A descriptive embedding comparison, not a human likeness verdict."""
import json
from pathlib import Path
import numpy as np
import soundfile as sf
import torch
import librosa
from safetensors.torch import load_file
from chatterbox.models.voice_encoder import VoiceEncoder

root=Path(__file__).resolve().parent.parent
torch.set_num_threads(4)
encoder=VoiceEncoder().eval()
encoder.load_state_dict(load_file(root/'models'/'chatterbox'/'ve.safetensors'))
reference,rate=sf.read(root/'data'/'samples'/'librispeech-1688-142285-0007.wav',dtype='float32')
generated,output_rate=sf.read(root/'data'/'smoke-api'/'narration.wav',dtype='float32')
if reference.ndim==2:reference=reference.mean(axis=1)
reference=librosa.resample(reference,orig_sr=rate,target_sr=16000)
generated=librosa.resample(generated,orig_sr=output_rate,target_sr=16000)
with torch.inference_mode():
    a=encoder.embeds_from_wavs([reference],sample_rate=16000,as_spk=True)
    b=encoder.embeds_from_wavs([generated],sample_rate=16000,as_spk=True)
score=float(np.dot(a,b)/(np.linalg.norm(a)*np.linalg.norm(b)))
report={'reference':'LibriSpeech 1688-142285-0007 (CC BY 4.0)','generated':'data/smoke-api/narration.wav','encoder':'Chatterbox VoiceEncoder','cosine_similarity':score,'interpretation':'Descriptive measurement using the same encoder family as the synthesis model. No calibrated pass threshold; not an independent or perceptual evaluation. Does not verify the user’s voice or Indian English accent.'}
(root/'data'/'smoke-api'/'similarity-report.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2))
