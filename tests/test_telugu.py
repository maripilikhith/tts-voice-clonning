"""Language routing and Unicode tests; inference is separately smoke-tested."""
from pathlib import Path
from types import SimpleNamespace
import unicodedata

import pytest
import regex

from backend import jobs, store
from backend.config import DATA
from backend.engine import EngineManager, engine
from backend.main import GenerationSettings, app
from backend.text import split_script
from fastapi.testclient import TestClient


def test_telugu_paragraphs_and_danda_are_preserved():
    script = 'నమస్కారం! మీరు ఎలా ఉన్నారు?\n\nఇది తెలుగు వాక్యం। మరో వాక్యం.'
    chunks = split_script(script)
    assert len(chunks) == 4
    assert [c['paragraph'] for c in chunks] == [0, 0, 1, 1]
    assert chunks[1]['paragraph_end']
    assert ' '.join(c['text'] for c in chunks) == ' '.join(script.split())


def test_telugu_long_words_keep_grapheme_clusters():
    text = unicodedata.normalize('NFC', 'శ్రీక్షేత్రం' * 90)
    chunks = split_script(text, limit=31)
    assert ''.join(c['text'] for c in chunks) == text
    original_clusters = regex.findall(r'\X', text)
    assert [cluster for c in chunks for cluster in regex.findall(r'\X', c['text'])] == original_clusters


def test_language_validation_and_english_default():
    assert GenerationSettings().language == 'en'
    assert GenerationSettings(language='te').language == 'te'
    client = TestClient(app, headers={'X-Voice-Studio':'local'})
    response = client.post('/api/jobs', json={'profile_id':'unused','script':'నమస్కారం','settings':{'language':'en'}})
    assert response.status_code == 400
    assert 'Choose Telugu' in response.json()['detail']


def test_switching_models_unloads_previous_before_loading():
    calls = []
    class FakeEngine:
        def __init__(self, name): self.name = name
        def downloaded(self): return True
        def load(self): calls.append(('load', self.name))
        def unload(self): calls.append(('unload', self.name))
        def generate(self, text, reference, settings, seed):
            calls.append(('generate', self.name, text, seed))
            return self.name
    manager = EngineManager()
    manager.engines = {key:FakeEngine(key) for key in ['en','te']}
    manager.load('en')
    assert manager.generate('తెలుగు',Path('reference.wav'),{'language':'te'},42) == 'te'
    manager.load('en')
    assert calls == [('load','en'),('unload','en'),('load','te'),('generate','te','తెలుగు',42),('unload','te'),('load','en')]


def test_missing_telugu_does_not_unload_english():
    manager = EngineManager()
    manager.engines['te'] = SimpleNamespace(downloaded=lambda:False,setup_command='setup-telugu.bat')
    with pytest.raises(RuntimeError, match='setup-telugu.bat'):
        manager.load('te')
    assert manager.language == 'en'


def test_telugu_job_snapshots_language_model_and_text(monkeypatch):
    monkeypatch.setattr(engine, 'require_available', lambda language, backend="classic":None)
    monkeypatch.setattr(jobs, 'submit', lambda identifier:None)
    ref_id = store.uid()
    directory = DATA / 'references' / ref_id
    directory.mkdir(parents=True)
    (directory / 'processed.wav').write_bytes(b'reference snapshot fixture')
    settings = GenerationSettings(language='te').model_dump()
    script = 'నమస్కారం!\n\nతెలుగు ప్రపంచానికి స్వాగతం.'
    created = jobs.create({'id':store.uid(),'name':'Test'}, {'id':ref_id}, script, settings)
    saved = store.get('jobs',created['id'])
    assert saved['settings']['language'] == 'te'
    assert saved['model'] == engine.for_language('te').model_id
    assert saved['script'] == script
    assert (DATA/'jobs'/saved['id']/'reference.wav').read_bytes() == b'reference snapshot fixture'


def test_health_reports_models_independently():
    health = TestClient(app).get('/api/health').json()
    assert health['languages'] == ['en','te','hi']
    assert set(health['models']) == {'en','te','hi','conversion'}


def test_invalid_acoustic_tokens_cannot_reach_telugu_decoder():
    import torch
    from backend.telugu_model import clean_speech_tokens
    tokens = torch.tensor([6561, 1, 7251, 6560, -1, 8193, 22, 6562, 33])
    assert clean_speech_tokens(tokens).tolist() == [1, 6560, 22]
    assert clean_speech_tokens(torch.tensor([[4, 5, 6]])).tolist() == [4, 5, 6]
    with pytest.raises(RuntimeError, match='no usable speech'):
        clean_speech_tokens(torch.tensor([6561, 7251, 6562]))
