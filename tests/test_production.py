import numpy as np
import pytest
import soundfile as sf
from fastapi.testclient import TestClient
from types import SimpleNamespace

from backend import jobs, store
from backend.config import DATA
from backend.engine import EngineManager, engine
from backend.main import app
from backend.metering import measure_audio
from backend.text import apply_pronunciations


def test_pronunciations_are_literal_non_cascading_and_unicode_aware():
    rules = [{'written': 'AI', 'spoken': 'A I'}, {'written': 'A I', 'spoken': 'wrong'},
             {'written': 'AI studio', 'spoken': 'voice studio'},
             {'written': 'కథ', 'spoken': 'కథనం'}, {'written': 'राम', 'spoken': 'रामा'}]
    assert apply_pronunciations('AI studio. AI, PAID. కథ కథలు. राम रामायण।', rules) == 'voice studio. A I, PAID. కథనం కథలు. रामा रामायण।'
    assert apply_pronunciations('C++ is here.', [{'written': 'C++', 'spoken': 'C plus plus'}]) == 'C plus plus is here.'
    with pytest.raises(ValueError):
        apply_pronunciations('hello', [{'written': ' ', 'spoken': 'hello'}])


def profile_fixture():
    reference_id, profile_id = store.uid(), store.uid()
    directory = DATA / 'references' / reference_id
    directory.mkdir()
    (directory / 'processed.wav').write_bytes(b'reference snapshot fixture')
    store.put('references', {'id': reference_id, 'profile_id': profile_id})
    store.put('profiles', {'id': profile_id, 'name': 'Test voice', 'active_reference': reference_id,
                          'reference_ids': [reference_id]})
    return profile_id


def test_preview_routes_engine_and_preserves_full_original_script(monkeypatch):
    calls = []
    monkeypatch.setattr(engine, 'require_available', lambda language, backend: calls.append((language, backend)))
    monkeypatch.setattr(jobs, 'submit', lambda identifier: None)
    client = TestClient(app, headers={'X-Voice-Studio': 'local'})
    script = 'మన AI studio.\n\nNext paragraph stays saved.'
    response = client.post('/api/jobs', json={'profile_id': profile_fixture(), 'mode': 'tenglish',
        'script': script, 'preview': True, 'settings': {'engine': 'volt',
        'pronunciations': [{'written': 'AI', 'spoken': 'A I'}], 'reference_text': 'Recorded words.'}})
    assert response.status_code == 201, response.text
    job = response.json()
    assert calls == [('te', 'volt')]
    assert job['script'] == script and job['is_preview']
    assert job['total_chunks'] == 1
    assert job['chunks'][0]['text'] == 'మన A I studio.'
    assert job['model'] == engine.volt.model_id
    assert job['settings']['reference_text'] == 'Recorded words.'
    assert 'Next paragraph' in job['spoken_script']


def test_engine_switches_release_previous_worker_but_share_volt_between_languages():
    calls = []
    def fake(name):
        return SimpleNamespace(downloaded=lambda: True, load=lambda: calls.append(('load', name)),
            unload=lambda: calls.append(('unload', name)))
    manager = EngineManager()
    manager.engines['en'], manager.volt, manager.conversion = fake('classic'), fake('volt'), fake('conversion')
    manager.load('en')
    manager.load('te', 'volt')
    manager.load('hi', 'volt')
    manager.load_conversion()
    assert calls == [('load', 'classic'), ('unload', 'classic'), ('load', 'volt'),
                     ('load', 'volt'), ('unload', 'volt'), ('load', 'conversion')]


def test_unavailable_volt_keeps_current_engine(monkeypatch):
    manager = EngineManager()
    monkeypatch.setattr(manager.volt, 'downloaded', lambda: False)
    with pytest.raises(RuntimeError, match='setup-volt.bat'):
        manager.load('te', 'volt')
    assert manager.backend == 'classic' and manager.language == 'en'


def test_delivery_metrics_are_finite_and_silence_is_not_a_quality_score(tmp_path):
    path = tmp_path / 'tone.wav'
    t = np.arange(48000) / 24000
    sf.write(path, .1 * np.sin(2 * np.pi * 440 * t), 24000, subtype='PCM_24')
    result = measure_audio(path)
    assert result['duration'] == 2 and result['bit_depth'] == 'PCM_24'
    assert result['clipped_samples'] == 0
    assert -21 < result['true_peak_dbtp'] < -19
    sf.write(path, np.zeros(48000), 24000, subtype='PCM_24')
    result = measure_audio(path)
    assert result['integrated_lufs'] is None and result['true_peak_dbtp'] is None
    assert result['warnings'] and result['rms_dbfs'] is None


@pytest.mark.parametrize('settings', [{'engine': 'remote'}, {'temperature': 5},
    {'pronunciations': [{'written': '', 'spoken': 'bad'}]}])
def test_invalid_production_settings_rejected(settings):
    response = TestClient(app, headers={'X-Voice-Studio': 'local'}).post('/api/jobs',
        json={'profile_id': 'unknown', 'script': 'test', 'settings': settings})
    assert response.status_code == 422
