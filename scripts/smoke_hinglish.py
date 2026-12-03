"""Generate real mixed Hindi/English speech with a permitted saved voice."""
import argparse
import json
import time
from pathlib import Path

import httpx
import numpy as np
import soundfile as sf

ROOT=Path(__file__).resolve().parent.parent
SCRIPT='नमस्ते, आज हमारी team meeting है।\n\nPlease join on time. हमारा new project ready है।'


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--profile-id',required=True)
    parser.add_argument('--output',type=Path,default=ROOT/'data'/'smoke-hinglish')
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=True)
    client=httpx.Client(base_url='http://127.0.0.1:8765/api',headers={'X-Voice-Studio':'local'},timeout=120)
    settings={'language':'hi','speed':1,'expressiveness':.5,'cfg_weight':.5,'sentence_pause':.2,'paragraph_pause':.55,'seed':42,'normalize':True}
    response=client.post('/jobs',json={'mode':'hinglish','profile_id':args.profile_id,'script':SCRIPT,'settings':settings})
    response.raise_for_status();job=response.json();identifier=job['id']
    (args.output/'job-id.txt').write_text(identifier)
    assert job['kind']=='hinglish' and job['settings']['language']=='hi'
    started=time.monotonic();previous=None
    while time.monotonic()-started<1800:
        response=client.get('/jobs/'+identifier);response.raise_for_status();job=response.json()
        state=(job['status'],job['completed_chunks'])
        if state!=previous:print(identifier[:8],state,flush=True);previous=state
        if job['status']=='complete':break
        if job['status'] in {'failed','cancelled','interrupted'}:raise RuntimeError(job.get('error') or job['status'])
        time.sleep(2)
    else:raise TimeoutError('Narration is still running; inspect its saved job.')
    assert job['script']==SCRIPT
    assert ' '.join(c['text'] for c in job['chunks'])==' '.join(SCRIPT.split())
    for format in ('wav','mp3','srt'):
        response=client.get(f'/jobs/{identifier}/audio/{format}?download=true');response.raise_for_status()
        (args.output/f'hinglish.{format}').write_bytes(response.content)
    audio,rate=sf.read(args.output/'hinglish.wav')
    assert rate==24000 and len(audio)>rate and np.isfinite(audio).all() and np.max(np.abs(audio))>.01
    subtitles=(args.output/'hinglish.srt').read_text(encoding='utf-8')
    assert 'team' in subtitles and 'meeting' in subtitles and 'हमारा' in subtitles
    report={'job_id':identifier,'kind':job['kind'],'model':job['model'],'language':job['settings']['language'],
            'duration':len(audio)/rate,'sample_rate':rate,'chunks':job['total_chunks'],
            'device':client.get('/health').json()['device'],'elapsed_seconds':round(time.monotonic()-started,2),
            'mixed_text_and_wav_mp3_srt':'passed',
            'quality_note':'Real mixed-text inference and exports verified. No human naturalness or personal speaker-similarity score is claimed.'}
    (args.output/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report),flush=True)


if __name__=='__main__':main()
