"""Real local voice conversion with a caller-supplied, permitted speech sample.

Creates a short MP3 fixture with deliberate pauses, then verifies CUDA/CPU
conversion, duration, preserved silence and export. Does not score pronunciation.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import httpx
import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from backend.audio import decode_reference, ffmpeg


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('source', type=Path)
    parser.add_argument('--profile-id', required=True)
    parser.add_argument('--output', type=Path, default=ROOT/'data'/'smoke-conversion')
    args = parser.parse_args()
    output = args.output
    output.mkdir(parents=True, exist_ok=True)
    decode_reference(args.source, output/'decoded.wav')
    source, sr = sf.read(output/'decoded.wav', dtype='float32')
    source = source[:10*sr]
    mid = len(source)//2
    source = np.concatenate([np.zeros(sr//2),source[:mid],np.zeros(sr),source[mid:],np.zeros(sr//2)])
    sf.write(output/'guide.wav', source, sr)
    ffmpeg(['-i',output/'guide.wav','-codec:a','libmp3lame','-b:a','192k',output/'guide.mp3'])
    client = httpx.Client(base_url='http://127.0.0.1:8765/api', headers={'X-Voice-Studio':'local'},timeout=120)
    with (output/'guide.mp3').open('rb') as media:
        response = client.post('/conversions',data={'profile_id':args.profile_id},files={'file':('Timing verification.mp3',media,'audio/mpeg')})
    response.raise_for_status()
    job=response.json();identifier=job['id']
    (output/'job-id.txt').write_text(identifier)
    started=time.monotonic();previous=None
    while time.monotonic()-started < 900:
        response=client.get('/jobs/'+identifier);response.raise_for_status();job=response.json()
        state=(job['status'],job['completed_chunks'])
        if state!=previous:print(identifier[:8],state,flush=True);previous=state
        if job['status']=='complete':break
        if job['status'] in {'failed','cancelled','interrupted'}:raise RuntimeError(job.get('error') or job['status'])
        time.sleep(2)
    else:raise TimeoutError('Conversion is still running; inspect the saved job.')
    for format in ('wav','mp3'):
        response=client.get(f'/jobs/{identifier}/audio/{format}?download=true');response.raise_for_status()
        (output/f'converted.{format}').write_bytes(response.content)
    audio,rate=sf.read(output/'converted.wav')
    assert rate==24000 and len(audio)==job['source_frames']
    assert np.isfinite(audio).all() and np.max(np.abs(audio))>.01
    cursor=0;gaps=[]
    for chunk in job['chunks']:
        assert np.all(audio[cursor:chunk['start_frame']]==0)
        if chunk['start_frame']>cursor:gaps.append([cursor/rate,chunk['start_frame']/rate])
        cursor=chunk['end_frame']
    assert np.all(audio[cursor:]==0)
    report={'job_id':identifier,'model':job['model'],'duration':len(audio)/rate,'source_duration':job['source_duration'],
            'segments':len(job['chunks']),'preserved_silence_intervals':gaps,'elapsed_seconds':round(time.monotonic()-started,2),
            'wav_mp3_exports':'passed','exact_duration_and_detected_pauses':'passed',
            'quality_note':'Real model output; pronunciation, delivery and voice similarity still require listening.'}
    (output/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report),flush=True)


if __name__=='__main__':main()
