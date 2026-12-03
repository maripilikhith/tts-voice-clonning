"""Real end-to-end API test. Uses no synthetic stand-in inference engine."""
import json
import argparse
from datetime import datetime
import sys
import time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
import httpx
import soundfile as sf
from backend.config import DATA

client = httpx.Client(base_url='http://127.0.0.1:8765',headers={'X-Voice-Studio':'local'},timeout=600)


def request(method,path,**kwargs):
    response = client.request(method,path,**kwargs)
    response.raise_for_status()
    return response


def wait_job(identifier):
    previous = None
    deadline = time.monotonic()+1800
    while time.monotonic()<deadline:
        job = request('GET',f'/api/jobs/{identifier}').json()
        status=(job['status'],job['completed_chunks'])
        if status!=previous:
            print(f"{job['status']}: {job['completed_chunks']}/{job['total_chunks']} chunks",flush=True)
            previous=status
        if job['status']=='complete':
            return job
        if job['status'] in {'failed','cancelled','interrupted'}:
            raise RuntimeError(job.get('error') or job['status'])
        time.sleep(2)
    raise TimeoutError('Inference did not finish within the 30-minute smoke-test deadline.')


parser=argparse.ArgumentParser()
parser.add_argument('--job-id', help='Verify exports for a previously generated smoke-test job')
args=parser.parse_args()
started=time.monotonic()
if args.job_id:
    job=request('GET',f'/api/jobs/{args.job_id}').json()
    profile={'id':job['profile_id']}
    reference={'id':job['reference_id']}
else:
    sample=DATA/'samples'/'librispeech-1688-142285-0007.wav'
    with sample.open('rb') as audio:
        reference=request('POST','/api/references',files={'file':(sample.name,audio,'audio/wav')}).json()
    request('POST',f"/api/references/{reference['id']}/process",json={'start':0,'end':7,'remove_dc':True})
    profile=request('POST','/api/profiles',json={'name':'Test reference · LibriSpeech CC BY 4.0','reference_ids':[reference['id']],'consent':True}).json()
    request('PATCH',f"/api/profiles/{profile['id']}",json={'name':'LibriSpeech test voice · CC BY 4.0'})
    job=request('POST','/api/jobs',json={'profile_id':profile['id'],'script':'Welcome to Voice Studio. This narration was generated on this computer.\n\nYour recordings and scripts stay local.','settings':{'seed':42}}).json()
job=wait_job(job['id'])
output=DATA/'smoke-api'
output.mkdir(exist_ok=True)
for kind in ['wav','mp3','srt']:
    response=request('GET',f"/api/jobs/{job['id']}/audio/{kind}",params={'bitrate':320,'download':'true'})
    (output/f'narration.{kind}').write_bytes(response.content)
info=sf.info(output/'narration.wav')
assert info.samplerate==24000 and info.frames>24000
assert (output/'narration.mp3').stat().st_size>1000
assert '-->' in (output/'narration.srt').read_text()
report={'profile_id':profile['id'],'job_id':job['id'],'reference_id':reference['id'],'chunks':job['total_chunks'],'paragraphs':len({c['paragraph'] for c in job['chunks']}),'duration':info.duration,'sample_rate':info.samplerate,'wav_subtype':info.subtype,'verification_seconds':time.monotonic()-started,'generation_wall_seconds':(datetime.fromisoformat(job['finished_at'])-datetime.fromisoformat(job['created_at'])).total_seconds(),'mp3_bitrate':320,'exports':['wav','mp3','srt'],'model':job['model'],'speaker_similarity':'Not verified by this automated test'}
(output/'report.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2))
