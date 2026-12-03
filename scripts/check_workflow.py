"""Exercise cancellation, chunk reuse, paragraph regeneration, and persistence.

Requires a completed scripts/smoke_api.py run and the local server running.
This makes genuine new Chatterbox model calls using the licensed test reference.
"""
import hashlib
import json
import subprocess
import time
from pathlib import Path

import httpx

ROOT=Path(__file__).resolve().parent.parent
DATA=ROOT/'data'
smoke=json.loads((DATA/'smoke-api'/'report.json').read_text())
client=httpx.Client(base_url='http://127.0.0.1:8765',headers={'X-Voice-Studio':'local'},timeout=600,trust_env=False)


def call(method,path,**kwargs):
    response=client.request(method,path,**kwargs)
    response.raise_for_status()
    return response.json()


def until(identifier,predicate):
    deadline=time.monotonic()+900
    last=None
    while time.monotonic()<deadline:
        job=call('GET',f'/api/jobs/{identifier}')
        state=(job['status'],job['completed_chunks'])
        if state!=last:
            print(f'{identifier[:8]}: {state}',flush=True)
            last=state
        if predicate(job):return job
        if job['status']=='failed':raise RuntimeError(job['error'])
        time.sleep(.25)
    raise TimeoutError('Workflow test exceeded its deadline.')


def signatures(identifier,indices):
    return {i:hashlib.sha256((DATA/'jobs'/identifier/f'chunk-{i:05d}.wav').read_bytes()).hexdigest() for i in indices}


job=call('POST','/api/jobs',json={'profile_id':smoke['profile_id'],'script':'This is the first part of our recovery test.\n\nThe second part uses the same reference voice.\n\nCompleted audio is saved on this computer.\n\nThe final part checks a reliable local workflow.','settings':{'seed':123}})
identifier=job['id']
until(identifier,lambda j:j['completed_chunks']>=1)
call('POST',f'/api/jobs/{identifier}/cancel')
cancelled=until(identifier,lambda j:j['status'] in {'cancelled','complete'})
assert cancelled['status']=='cancelled','Generation completed too quickly to exercise cancellation; rerun with longer sentences.'
completed=[c['index'] for c in cancelled['chunks'] if c['status']=='complete']
before=signatures(identifier,completed)
call('POST',f'/api/jobs/{identifier}/resume')
finished=until(identifier,lambda j:j['status']=='complete')
assert signatures(identifier,completed)==before,'Resume regenerated a completed chunk.'
untouched=[c['index'] for c in finished['chunks'] if c['paragraph']!=3]
kept=signatures(identifier,untouched)
call('POST',f'/api/jobs/{identifier}/paragraphs/3/regenerate')
until(identifier,lambda j:j['status']=='complete')
assert signatures(identifier,untouched)==kept,'Paragraph regeneration changed unrelated chunks.'

call('POST','/api/shutdown')
for _ in range(60):
    time.sleep(.5)
    try: client.get('/api/health',timeout=1).raise_for_status()
    except httpx.HTTPError: break
else: raise RuntimeError('The server did not shut down.')
subprocess.run(['powershell.exe','-NoProfile','-ExecutionPolicy','Bypass','-File',str(ROOT/'scripts'/'start.ps1'),'-NoBrowser'],cwd=ROOT,check=True)
reopened=call('GET',f'/api/jobs/{identifier}')
assert reopened['status']=='complete'
assert any(p['id']==smoke['profile_id'] for p in call('GET','/api/profiles'))
assert signatures(identifier,untouched)==kept
report={'cancellation':'passed','saved_chunks_after_cancel':len(completed),'resume_preserved_chunk_hashes':True,'paragraph_regeneration_preserved_other_hashes':True,'history_survived_process_restart':True,'profile_survived_process_restart':True,'test_job':identifier}
call('DELETE',f'/api/jobs/{identifier}')
assert not (DATA/'jobs'/identifier).exists()
report['generation_delete_removed_audio_and_reference_snapshot']=True
(DATA/'smoke-api'/'workflow-report.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2),flush=True)
