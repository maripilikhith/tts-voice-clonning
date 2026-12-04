"""Clean selected local saved takes, preserving originals; write private evidence."""
import argparse
import hashlib
import json
import time
from pathlib import Path

import httpx
import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parent.parent


def level_matched_quiet_reduction(before, after, sr):
    # Proxy on the same low-energy frames, not a perceptual naturalness/SNR score.
    hop = sr//50
    count = min(len(before),len(after))//hop
    a = np.sqrt(np.mean(before[:count*hop].reshape(count,hop)**2,axis=1))
    b = np.sqrt(np.mean(after[:count*hop].reshape(count,hop)**2,axis=1))
    valid = a > 1e-7
    if not np.any(valid): return None
    voiced = a >= np.percentile(a[valid],70)
    match = np.sqrt(np.mean(a[voiced]**2)/max(1e-15,np.mean(b[voiced]**2)))
    quiet = valid & (a <= np.percentile(a[valid],15))
    return round(float(10*np.log10(np.mean(a[quiet]**2)/max(1e-15,np.mean((b[quiet]*match)**2)))),2)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--job-id',action='append',required=True)
    parser.add_argument('--level',choices=['balanced','strong'],default='balanced')
    args = parser.parse_args()
    output = ROOT/'data'/'audio-quality';output.mkdir(exist_ok=True)
    client = httpx.Client(base_url='http://127.0.0.1:8765/api',headers={'X-Voice-Studio':'local'},timeout=120)
    reports = []
    for identifier in args.job_id:
        source = ROOT/'data'/'jobs'/identifier
        original = hashlib.sha256((source/'output.wav').read_bytes()).hexdigest()
        chunks = {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in source.glob('chunk-*.wav')}
        response = client.post(f'/jobs/{identifier}/cleanup',json={'cleanup':args.level});response.raise_for_status()
        job = response.json();started = time.monotonic()
        while time.monotonic()-started < 900:
            response = client.get('/jobs/'+job['id']);response.raise_for_status();job=response.json()
            if job['status']=='complete': break
            if job['status'] in {'failed','cancelled','interrupted'}: raise RuntimeError(job.get('error') or job['status'])
            time.sleep(1)
        else: raise TimeoutError('Saved cleanup job is still running.')
        assert original==hashlib.sha256((source/'output.wav').read_bytes()).hexdigest()
        assert all(digest==hashlib.sha256((source/name).read_bytes()).hexdigest() for name,digest in chunks.items())
        before,sr = sf.read(source/'output.wav')
        after,after_sr = sf.read(ROOT/'data'/'jobs'/job['id']/'output.wav')
        assert sr==after_sr and np.isfinite(after).all()
        if job.get('kind') == 'conversion':
            assert len(after)==len(before)
        else:
            # atempo matches waveform periods; cleaning can change its final few ms.
            assert abs(len(after)-len(before)) < sr*.05
        assert np.max(np.abs(after))<=.842
        for format in ('wav','mp3'):
            response=client.get(f"/jobs/{job['id']}/audio/{format}");response.raise_for_status()
        response=client.get(f"/jobs/{job['id']}/before-cleanup");response.raise_for_status()
        assert hashlib.sha256(response.content).hexdigest()==original
        report={'original_job':identifier,'cleaned_job':job['id'],'kind':job.get('kind','studio'),
                'language':job['settings']['language'],'cleanup':args.level,'seconds':len(after)/sr,
                'duration_change_ms':round((len(after)-len(before))*1000/sr,2),
                'level_matched_quiet_reduction_db':level_matched_quiet_reduction(before,after,sr),
                'original_and_chunks_unchanged':True,'wav_mp3_and_comparison':'passed',
                'elapsed_seconds':round(time.monotonic()-started,2)}
        reports.append(report);print(json.dumps(report),flush=True)
        (output/'cleanup-report.json').write_text(json.dumps(reports,indent=2),encoding='utf-8')


if __name__=='__main__': main()
