import io

import numpy as np
import pytest
import soundfile as sf
from fastapi.testclient import TestClient

from backend import jobs, store
from backend.audio import ffmpeg
from backend.config import DATA
from backend.conversion import speech_chunks, fit_chunk, assemble_conversion
from backend.engine import engine, EngineManager
from backend.main import app

client = TestClient(app, headers={'X-Voice-Studio':'local'})
SR = 24000


def signal():
    tone = .2*np.sin(2*np.pi*220*np.arange(SR)/SR)
    return np.concatenate([np.zeros(SR//2), tone, np.zeros(SR), tone, np.zeros(SR//2)])


@pytest.fixture
def profile():
    ref_id, profile_id = store.uid(), store.uid()
    directory = DATA/'references'/ref_id
    directory.mkdir()
    sf.write(directory/'processed.wav', signal(), SR)
    store.put('references', {'id':ref_id,'profile_id':profile_id,'processed':True})
    return store.put('profiles', {'id':profile_id,'name':'Conversion test voice','active_reference':ref_id,'reference_ids':[ref_id]})


def test_timeline_retains_start_middle_end_silence_and_exact_duration(tmp_path):
    source = signal()
    sf.write(tmp_path/'source.wav', source, SR)
    chunks, frames = speech_chunks(tmp_path/'source.wav')
    assert len(chunks) == 2
    for chunk in chunks:
        # Deliberately return a different duration to exercise pitch-preserving fitting.
        fit_chunk(np.tile(source[SR//2:SR],3), tmp_path/f"chunk-{chunk['index']:05d}.wav", chunk['end_frame']-chunk['start_frame'])
    assemble_conversion({'chunks':chunks,'source_frames':frames}, tmp_path)
    output, sr = sf.read(tmp_path/'output.wav')
    assert sr == SR and len(output) == len(source)
    cursor = 0
    for chunk in chunks:
        assert np.all(output[cursor:chunk['start_frame']] == 0)
        assert np.max(np.abs(output[chunk['start_frame']:chunk['end_frame']])) > .05
        cursor = chunk['end_frame']
    assert np.all(output[cursor:] == 0)


def test_silence_rejected_and_long_speech_bounded(tmp_path):
    path = tmp_path/'source.wav'
    sf.write(path, np.zeros(SR), SR)
    with pytest.raises(ValueError, match='No clear speech'):
        speech_chunks(path)
    sf.write(path, np.tile(signal()[SR//2:SR*3//2], 45), SR)
    chunks, frames = speech_chunks(path)
    assert frames == SR*45
    assert all(0 < c['end_frame']-c['start_frame'] <= 15*SR for c in chunks)
    assert sum(c['end_frame']-c['start_frame'] for c in chunks) == frames


def test_room_noise_does_not_fill_the_source_pauses(tmp_path):
    source = signal() + np.random.default_rng(2).normal(0, .008, len(signal()))
    sf.write(tmp_path/'source.wav', source, SR, subtype='FLOAT')
    chunks, frames = speech_chunks(tmp_path/'source.wav')
    assert frames == len(source) and len(chunks) == 2
    assert chunks[0]['end_frame'] < SR*1.7
    assert chunks[1]['start_frame'] > SR*2.3


@pytest.mark.parametrize('extension', ['.mp3','.mp4'])
def test_media_upload_conversion_resume_export_and_delete(profile, tmp_path, monkeypatch, extension):
    source = tmp_path/'source.wav'
    sf.write(source, signal(), SR)
    media = tmp_path/('reference'+extension)
    if extension == '.mp4':
        ffmpeg(['-f','lavfi','-i','color=c=black:s=160x90:r=10','-i',source,'-shortest','-c:v','libx264','-c:a','aac',media])
    else:
        ffmpeg(['-i',source,'-c:a','libmp3lame',media])
    monkeypatch.setattr(engine,'require_conversion',lambda:None)
    monkeypatch.setattr(engine,'load_conversion',lambda:None)
    monkeypatch.setattr(jobs.pool,'submit',lambda *args:None)
    calls=[]
    def convert(path, reference, seed):
        calls.append(seed)
        assert reference.read_bytes() == (DATA/'references'/profile['active_reference']/'processed.wav').read_bytes()
        return sf.read(path,dtype='float32')[0]
    monkeypatch.setattr(engine,'convert',convert)
    response=client.post('/api/conversions',data={'profile_id':profile['id'],'cleanup':'off'},files={'file':('reference'+extension,media.read_bytes())})
    assert response.status_code == 201, response.text
    job=response.json(); identifier=job['id']
    assert job['kind']=='conversion' and job['total_chunks']==2
    assert client.get(f'/api/jobs/{identifier}/source').status_code==200
    jobs.cancel(identifier); jobs.run(identifier)
    assert store.get('jobs',identifier)['status']=='cancelled'
    assert client.post(f'/api/jobs/{identifier}/resume').status_code==200
    jobs.run(identifier)
    saved=store.get('jobs',identifier)
    assert saved['status']=='complete', saved['error']
    assert saved['duration'] == job['source_duration']
    assert len(calls)==2
    assert client.get(f'/api/jobs/{identifier}/audio/wav').status_code==200
    assert client.get(f'/api/jobs/{identifier}/audio/mp3?download=true').status_code==200
    assert client.get(f'/api/jobs/{identifier}/audio/srt').status_code==400
    assert client.post(f'/api/jobs/{identifier}/paragraphs/0/regenerate').status_code==400
    # A resumed assembly uses cached converted segments instead of running them again.
    store.patch('jobs',identifier,status='interrupted')
    jobs.submit(identifier); jobs.run(identifier)
    assert len(calls)==2 and store.get('jobs',identifier)['status']=='complete'
    assert client.delete(f'/api/jobs/{identifier}').status_code==200
    assert not (DATA/'jobs'/identifier).exists()


def test_invalid_uploads_leave_no_jobs_or_files(profile, monkeypatch):
    monkeypatch.setattr(engine,'require_conversion',lambda:None)
    before=set((DATA/'jobs').iterdir())
    for name,data,status in [('bad.exe',b'bad',415),('bad.mp4',b'bad',400),('playlist.mp3',b"ffconcat version 1.0\nfile 'secret'",400)]:
        response=client.post('/api/conversions',data={'profile_id':profile['id']},files={'file':(name,data)})
        assert response.status_code==status,response.text
    buffer=io.BytesIO();sf.write(buffer,np.zeros(SR),SR,format='WAV')
    assert client.post('/api/conversions',data={'profile_id':profile['id']},files={'file':('silent.wav',buffer.getvalue())}).status_code==400
    assert set((DATA/'jobs').iterdir())==before


def test_conversion_and_text_models_never_remain_loaded_together():
    manager=EngineManager(); calls=[]
    class Fake:
        def __init__(self,name):self.name=name
        def downloaded(self):return True
        def load(self):calls.append(('load',self.name))
        def unload(self):calls.append(('unload',self.name))
    manager.engines={k:Fake(k) for k in ['en','te']};manager.conversion=Fake('vc')
    manager.load('te');manager.load_conversion();manager.load('en')
    assert calls==[('unload','en'),('load','te'),('unload','te'),('load','vc'),('unload','vc'),('load','en')]
