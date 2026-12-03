"""Actual Telugu API inference, English regression and paragraph recovery.

Uses only the separately downloaded licensed FLEURS validation sample. Does
not claim human pronunciation ratings or user-specific speaker similarity.
"""
import hashlib
import json
import time
from pathlib import Path

import httpx
import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / 'data' / 'smoke-telugu'
OUTPUT.mkdir(parents=True, exist_ok=True)
client = httpx.Client(base_url='http://127.0.0.1:8765/api', headers={'X-Voice-Studio':'local'}, timeout=120)


def request(method, path, **kwargs):
    response = client.request(method, path, **kwargs)
    response.raise_for_status()
    return response.json()


def wait(identifier):
    start = time.monotonic()
    last = None
    while time.monotonic()-start < 1800:
        job = request('GET', '/jobs/'+identifier)
        state = (job['status'], job['completed_chunks'])
        if state != last:
            print(f"{identifier[:8]}: {state}", flush=True)
            last = state
        if job['status'] == 'complete':
            return job
        if job['status'] in ['failed','cancelled','interrupted']:
            raise RuntimeError(job.get('error') or job['status'])
        time.sleep(2)
    raise TimeoutError('Inference took more than 30 minutes. The job remains saved.')


def main():
    profiles = request('GET','/profiles')
    profile = next((p for p in profiles if p['name']=='Telugu test voice · FLEURS CC BY 4.0'), None)
    if not profile:
        with (ROOT/'data/samples/fleurs-telugu-1519.wav').open('rb') as f:
            reference = request('POST','/references',files={'file':('fleurs-telugu-1519.wav',f,'audio/wav')})
        request('POST',f"/references/{reference['id']}/process",json={'start':0,'end':min(11,reference['duration'])})
        profile = request('POST','/profiles',json={'name':'Telugu test voice · FLEURS CC BY 4.0','reference_ids':[reference['id']],'consent':True})
    script = 'నమస్కారం, మీరు ఎలా ఉన్నారు?\n\nమన తెలుగు భాష చాలా అందమైనది.'
    started = time.monotonic()
    created = request('POST','/jobs',json={'profile_id':profile['id'],'script':script,'settings':{'language':'te','seed':42}})
    (OUTPUT/'job-id.txt').write_text(created['id'])
    job = wait(created['id'])
    report = {'telugu_job_id':job['id'],'profile_id':profile['id'],'input':script,'model':job['model'],'language':job['settings']['language'],'sample_rate':job['sample_rate'],'duration':job['duration'],'generation_seconds':time.monotonic()-started}
    assert job['settings']['language'] == 'te' and 'telugu' in job['model']
    assert job['sample_rate'] == 24000 and job['duration'] > 1
    for extension in ['wav','mp3','srt']:
        response = client.get(f"/jobs/{job['id']}/audio/{extension}?bitrate=320&download=true")
        response.raise_for_status()
        (OUTPUT/f'telugu.{extension}').write_bytes(response.content)
    samples, sr = sf.read(OUTPUT/'telugu.wav')
    assert np.isfinite(samples).all() and np.max(np.abs(samples)) > .01
    assert 'మన తెలుగు' in (OUTPUT/'telugu.srt').read_text(encoding='utf-8')
    report['wav_mp3_srt'] = 'passed'
    english_profile = next((p for p in profiles if p['name']=='LibriSpeech test voice · CC BY 4.0'), None)
    if english_profile is None:
        raise RuntimeError('The licensed English test profile is missing; select a licensed test reference before continuing.')
    english = request('POST','/jobs',json={'profile_id':english_profile['id'],'script':'English narration still works alongside Telugu.','settings':{'language':'en'}})
    english = wait(english['id'])
    health = request('GET','/health')
    assert health['models']['te']['state'] == 'unloaded'
    assert health['active_language'] == 'en' and health['model'] == 'chatterbox-english-0.1.2'
    report['english_job_id'] = english['id']
    report['english_switch'] = 'passed'
    chunk = ROOT/'data/jobs'/job['id']/'chunk-00000.wav'
    before = hashlib.sha256(chunk.read_bytes()).hexdigest()
    request('POST',f"/jobs/{job['id']}/paragraphs/1/regenerate")
    wait(job['id'])
    assert hashlib.sha256(chunk.read_bytes()).hexdigest() == before
    health = request('GET','/health')
    assert health['active_language'] == 'te' and health['models']['en']['state'] == 'unloaded'
    report['telugu_paragraph_regeneration_and_switch_back'] = 'passed'
    report['quality_note'] = 'Real model inference, export and language routing verified. Pronunciation and personal voice similarity require listening; no human quality score claimed.'
    (OUTPUT/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False,indent=2),flush=True)


if __name__=='__main__':
    main()
