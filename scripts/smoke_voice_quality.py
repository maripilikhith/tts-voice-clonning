"""Run one real Telugu take through cleaned reference conditioning and mastering."""
import argparse
import hashlib
import json
import time
from pathlib import Path

import httpx
import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parent.parent


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--profile-id',required=True);args=parser.parse_args()
    client=httpx.Client(base_url='http://127.0.0.1:8765/api',headers={'X-Voice-Studio':'local'},timeout=120)
    response=client.get('/profiles');response.raise_for_status()
    profile=next(p for p in response.json() if p['id']==args.profile_id)
    reference=ROOT/'data'/'references'/profile['active_reference']/'processed.wav'
    original_hash=hashlib.sha256(reference.read_bytes()).hexdigest()
    response=client.post('/jobs',json={'profile_id':args.profile_id,'script':'నమస్కారం, మన కొత్త కథను సహజంగా చెప్పుకుందాం.','settings':{'language':'te','cleanup':'balanced','expressiveness':.5,'cfg_weight':.5,'seed':42}})
    response.raise_for_status();job=response.json();started=time.monotonic();previous=None
    while time.monotonic()-started<1800:
        response=client.get('/jobs/'+job['id']);response.raise_for_status();job=response.json()
        state=(job['status'],job['completed_chunks'])
        if state!=previous:print(job['id'][:8],state,flush=True);previous=state
        if job['status']=='complete':break
        if job['status'] in {'failed','interrupted','cancelled'}:raise RuntimeError(job.get('error') or job['status'])
        time.sleep(2)
    else:raise TimeoutError('Real synthesis is still running; inspect the saved job.')
    directory=ROOT/'data'/'jobs'/job['id']
    conditioning,sr=sf.read(directory/'conditioning-v1.wav')
    original,_=sf.read(directory/'reference.wav')
    output,rate=sf.read(directory/'output.wav')
    assert hashlib.sha256(reference.read_bytes()).hexdigest()==original_hash
    assert np.max(np.abs(conditioning))<=.89 and len(conditioning)==len(original)
    assert rate==24000 and np.isfinite(output).all() and len(output)>rate
    for format in ['wav','mp3','srt']:
        response=client.get(f"/jobs/{job['id']}/audio/{format}");response.raise_for_status()
    def rms_db(a):return round(float(20*np.log10(np.sqrt(np.mean(a*a))+1e-12)),2)
    report={'job_id':job['id'],'language':'te','cleanup':'balanced','duration':len(output)/rate,
            'reference_rms_db':rms_db(original),'conditioning_rms_db':rms_db(conditioning),
            'output_rms_db':rms_db(output),'device':client.get('/health').json()['device'],
            'original_reference_unchanged':True,'wav_mp3_srt':'passed',
            'elapsed_seconds':round(time.monotonic()-started,2)}
    (ROOT/'data'/'audio-quality'/'generation-report.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(report),flush=True)


if __name__=='__main__':main()
