from fastapi.testclient import TestClient

from backend import jobs, store
from backend.config import DATA
from backend.engine import engine
from backend.main import app


def test_tenglish_routes_mixed_text_to_telugu_and_keeps_english_default(monkeypatch):
    requested=[]
    monkeypatch.setattr(engine,'require_available',lambda language:requested.append(language))
    monkeypatch.setattr(jobs,'submit',lambda identifier:None)
    reference_id,profile_id=store.uid(),store.uid()
    directory=DATA/'references'/reference_id
    directory.mkdir()
    (directory/'processed.wav').write_bytes(b'voice snapshot fixture')
    store.put('references',{'id':reference_id,'profile_id':profile_id})
    store.put('profiles',{'id':profile_id,'name':'Test voice','active_reference':reference_id,'reference_ids':[reference_id]})
    client=TestClient(app,headers={'X-Voice-Studio':'local'})
    script='నేను office కి వెళ్తున్నాను.\n\nEvening meeting ఉంది, please join on time.'
    # Even an old/default English language value cannot misroute this section.
    response=client.post('/api/jobs',json={'mode':'tenglish','profile_id':profile_id,'script':script,'settings':{'language':'en','sentence_pause':.2,'paragraph_pause':.55}})
    assert response.status_code==201,response.text
    saved=store.get('jobs',response.json()['id'])
    assert saved['kind']=='tenglish'
    assert saved['settings']['language']=='te'
    assert saved['model']==engine.for_language('te').model_id
    assert saved['script']==script
    assert ' '.join(c['text'] for c in saved['chunks'])==' '.join(script.split())
    assert [c['paragraph'] for c in saved['chunks']]==[0,1]
    assert saved['settings']['paragraph_pause']==.55
    assert (DATA/'jobs'/saved['id']/'reference.wav').read_bytes()==b'voice snapshot fixture'
    ordinary=client.post('/api/jobs',json={'profile_id':profile_id,'script':'English remains available.'})
    assert ordinary.status_code==201
    assert ordinary.json()['settings']['language']=='en'
    assert ordinary.json().get('kind') is None
    assert requested==['te','en']


def test_tenglish_reports_missing_model_before_creating_a_job(monkeypatch):
    def unavailable(language):
        assert language=='te'
        raise RuntimeError('Telugu model is not installed. Run setup-telugu.bat, then try again.')
    monkeypatch.setattr(engine,'require_available',unavailable)
    profile_id,reference_id=store.uid(),store.uid()
    store.put('profiles',{'id':profile_id,'active_reference':reference_id,'reference_ids':[reference_id]})
    store.put('references',{'id':reference_id})
    before={j['id'] for j in store.all_items('jobs')}
    client=TestClient(app,headers={'X-Voice-Studio':'local'})
    response=client.post('/api/jobs',json={'mode':'tenglish','profile_id':profile_id,'script':'మన new project.'})
    assert response.status_code==503
    assert 'setup-telugu.bat' in response.json()['detail']
    assert {j['id'] for j in store.all_items('jobs')}==before
