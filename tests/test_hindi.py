from types import SimpleNamespace

from fastapi.testclient import TestClient

from backend.engine import EngineManager, HindiEngine
from backend.main import app
from backend.text import split_script


def test_hindi_engine_passes_hindi_tag_and_original_mixed_text():
    calls = []
    selected = HindiEngine()
    selected.model = SimpleNamespace(generate=lambda text, **kwargs: calls.append((text, kwargs)))
    script = 'आज की meeting ready है। Please join on time.'
    selected._synthesize(script, {'expressiveness': .5, 'cfg_weight': .45})
    assert calls == [(script, {'language_id': 'hi', 'exaggeration': .5, 'cfg_weight': .45})]


def test_switching_hindi_telugu_and_conversion_releases_previous_model():
    calls = []
    def fake(name):
        return SimpleNamespace(downloaded=lambda: True, load=lambda: calls.append(('load', name)), unload=lambda: calls.append(('unload', name)))
    manager = EngineManager()
    manager.engines = {code: fake(code) for code in ['en', 'te', 'hi']}
    manager.conversion = fake('conversion')
    manager.load('hi'); manager.load('te'); manager.load_conversion(); manager.load('hi')
    assert calls == [('unload','en'),('load','hi'),('unload','hi'),('load','te'),('unload','te'),('load','conversion'),('unload','conversion'),('load','hi')]


def test_hindi_danda_paragraphs_and_english_words_survive_chunking():
    script = 'नमस्ते! आज हमारी meeting है।\n\nPlease join on time. धन्यवाद।'
    chunks = split_script(script)
    assert [c['paragraph'] for c in chunks] == [0, 0, 1, 1]
    assert ' '.join(c['text'] for c in chunks) == ' '.join(script.split())
    response = TestClient(app, headers={'X-Voice-Studio':'local'}).post('/api/jobs', json={'profile_id':'unused', 'script':script, 'settings':{'language':'en'}})
    assert response.status_code == 400
    assert 'Hinglish' in response.json()['detail']
