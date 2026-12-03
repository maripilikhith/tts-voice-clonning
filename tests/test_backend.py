import io
import os
import tempfile
import subprocess
import shutil
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf
from fastapi.testclient import TestClient
from backend import jobs, store
from backend.audio import assemble
from backend.config import DATA
from backend.main import app
from backend.text import split_script

client = TestClient(app, headers={'X-Voice-Studio':'local'})


def test_sentence_boundaries_preserve_content():
    text = 'Dr. Rao paid 3.14 rupees. Is that right?\n\nYes, it is.'
    chunks = split_script(text)
    assert [c['text'] for c in chunks] == ['Dr. Rao paid 3.14 rupees.', 'Is that right?', 'Yes, it is.']
    assert chunks[1]['paragraph_end']
    assert chunks[2]['paragraph'] == 1


def test_hour_long_script_has_bounded_chunks():
    text = ('This is a long narration about science, history, and our shared future. '*650)
    chunks = split_script(text)
    assert len(chunks) == 650
    assert all(len(c['text']) <= 260 for c in chunks)
    assert ' '.join(c['text'] for c in chunks) == text.strip()


def test_oversized_sentence_does_not_lose_words():
    text = ' '.join(['language']*500)
    assert ' '.join(c['text'] for c in split_script(text)) == text


def sample_wav():
    # Signal fixture tests decoding only, never presented as model speech.
    buffer = io.BytesIO()
    sf.write(buffer, .2*np.sin(2*np.pi*220*np.arange(16000*7)/16000), 16000, format='WAV')
    return buffer.getvalue()


def test_origin_and_filesystem_protection():
    assert client.post('/api/model/unload', headers={'Origin':'https://evil.example'}).status_code == 403
    assert TestClient(app).post('/api/model/unload').status_code == 403
    assert client.get('/api/references/not-an-id/audio/decoded').status_code == 404
    assert client.post('/api/references', files={'file':('bad.wav',b'not audio')}).status_code == 400
    assert client.post('/api/references', files={'file':('bad.exe',b'anything')}).status_code == 415
    playlist=b"ffconcat version 1.0\nfile 'file:///C:/Windows/media/Alarm01.wav'\n"
    assert client.post('/api/references',files={'file':('disguised.wav',playlist)}).status_code==400


def test_reference_profile_lifecycle():
    response = client.post('/api/references', files={'file':('test.wav',sample_wav(),'audio/wav')})
    assert response.status_code == 201, response.text
    ref = response.json()
    assert ref['sample_rate'] == 16000
    processed = client.post(f"/api/references/{ref['id']}/process", json={'start':1,'end':6})
    assert processed.status_code == 200
    assert processed.json()['processed_duration'] == pytest.approx(5)
    body = {'name':'Test voice','reference_ids':[ref['id']],'consent':True}
    profile = client.post('/api/profiles',json=body).json()
    assert profile['active_reference'] == ref['id']
    assert store.get('profiles',profile['id'])['name'] == 'Test voice'
    assert client.patch(f"/api/profiles/{profile['id']}",json={'name':'Renamed'}).status_code == 200
    assert client.get(f"/api/references/{ref['id']}/audio/original").status_code == 200
    assert client.delete(f"/api/profiles/{profile['id']}").status_code == 200
    assert not (DATA/'references'/ref['id']).exists()
    assert client.get(f"/api/references/{ref['id']}/audio/original").status_code == 404


def test_browser_webm_without_container_duration(tmp_path):
    source=tmp_path/'source.wav'
    source.write_bytes(sample_wav())
    result=subprocess.run([shutil.which('ffmpeg'),'-v','error','-i',str(source),'-c:a','libopus','-f','webm','pipe:1'],capture_output=True,check=True)
    response=client.post('/api/references',files={'file':('microphone.webm',result.stdout,'audio/webm')})
    assert response.status_code==201,response.text
    assert response.json()['duration']==pytest.approx(7,abs=.1)
    client.delete(f"/api/references/{response.json()['id']}")


def test_recovery_preserves_completed_chunks():
    item = {'id':store.uid(),'status':'generating','chunks':[{'status':'complete'}, {'status':'generating'}]}
    store.put('jobs',item)
    jobs.recover()
    recovered = store.get('jobs',item['id'])
    assert recovered['status'] == 'interrupted'
    assert recovered['chunks'][0]['status'] == 'complete'


def test_streamed_assembly_pauses_speed_and_subtitles(tmp_path):
    sr = 24000
    for i in range(2):
        sf.write(tmp_path/f'chunk-{i:05d}.wav', np.ones(sr,dtype=np.float32)*.1, sr)
    job = {'chunks':[{'index':0,'text':'First.','paragraph_end':True,'sentence_end':True}, {'index':1,'text':'Second.','sentence_end':True}], 'settings':{'speed':1,'normalize':False,'sentence_pause':.2,'paragraph_pause':.7}}
    duration = assemble(job,tmp_path,sr)
    assert duration == pytest.approx(2.7)
    audio, rate = sf.read(tmp_path/'output.wav')
    assert rate == sr
    assert np.max(np.abs(audio[sr:sr+int(.7*sr)])) == 0
    assert '00:00:01,700 --> 00:00:02,700' in (tmp_path/'estimated.srt').read_text()


def test_generation_rejects_invalid_controls():
    response = client.post('/api/jobs', json={'profile_id':'anything','script':'Hello','settings':{'language':'unsupported'}})
    assert response.status_code == 422
    response = client.post('/api/jobs', json={'profile_id':'anything','script':'Hello','settings':{'speed':20}})
    assert response.status_code == 422


def test_exports_parse_bitrate_from_query_string():
    identifier=store.uid()
    directory=DATA/'jobs'/identifier
    directory.mkdir()
    sf.write(directory/'output.wav',.1*np.sin(2*np.pi*220*np.arange(24000)/24000),24000,subtype='PCM_24')
    (directory/'estimated.srt').write_text('1\n00:00:00,000 --> 00:00:01,000\nTest\n')
    store.put('jobs',{'id':identifier,'status':'complete','sample_rate':24000})
    for format in ['wav','mp3','srt']:
        response=client.get(f'/api/jobs/{identifier}/audio/{format}?bitrate=320&download=true')
        assert response.status_code==200,response.text
        assert 'attachment' in response.headers['content-disposition']
    assert client.get(f'/api/jobs/{identifier}/audio/mp3?bitrate=999').status_code==422
    client.delete(f'/api/jobs/{identifier}')
