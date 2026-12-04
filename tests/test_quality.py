import hashlib

import numpy as np
import pytest
import soundfile as sf
from fastapi.testclient import TestClient

from backend import jobs, store
from backend.audio import master_audio
from backend.config import DATA
from backend.engine import engine
from backend.main import app
from backend.quality import clean_samples, prepare_reference

SR = 24000


def noisy_speech_fixture():
    # Modulated harmonics are a signal-processing fixture, not claimed model speech.
    t = np.arange(SR*4)/SR
    envelope = np.where((t > 1) & (t < 3), .12*(1+.5*np.sin(2*np.pi*3*t)), 0)
    speech = envelope*(np.sin(2*np.pi*220*t)+.4*np.sin(2*np.pi*440*t))
    noise = .009*np.random.default_rng(7).standard_normal(len(t))+.012*np.sin(2*np.pi*50*t)
    return speech, speech+noise


@pytest.mark.parametrize('level,minimum', [('balanced',7),('strong',10)])
def test_cleanup_reduces_known_noise_without_shifting_or_muting_speech(level, minimum):
    speech, noisy = noisy_speech_fixture()
    before = noisy.copy()
    cleaned = clean_samples(noisy, SR, level)
    quiet = slice(SR//4, SR*3//4)
    reduction = 20*np.log10(np.std(noisy[quiet])/np.std(cleaned[quiet]))
    assert reduction > minimum
    assert np.dot(cleaned, speech)/np.dot(speech, speech) > .90
    assert len(cleaned) == len(noisy) and np.isfinite(cleaned).all()
    assert np.array_equal(before, noisy)
    # Correlation in speech has its maximum at zero lag, preserving conversion timing.
    from scipy.signal import correlate, correlation_lags
    correlations = correlate(cleaned, speech, method='fft')
    lags = correlation_lags(len(cleaned), len(speech))
    assert lags[np.argmax(correlations)] == 0


def test_silence_clean_voice_and_off_do_not_gain_noise():
    assert not np.any(clean_samples(np.zeros(SR), SR))
    _, noisy = noisy_speech_fixture()
    assert np.array_equal(clean_samples(noisy, SR, 'off'), noisy.astype(np.float32))
    tone = .1*np.sin(2*np.pi*220*np.arange(SR)/SR)
    cleaned = clean_samples(tone, SR)
    assert np.std(cleaned[2000:-2000])/np.std(tone[2000:-2000]) > .99
    with pytest.raises(ValueError, match='finite'):
        clean_samples(np.array([np.nan]), SR)


def test_conditioning_copy_protects_original_and_has_bounded_gain(tmp_path):
    speech, noisy = noisy_speech_fixture()
    sf.write(tmp_path/'reference.wav', noisy*.02, SR, subtype='FLOAT')
    original = (tmp_path/'reference.wav').read_bytes()
    prepared = prepare_reference(tmp_path, 'balanced')
    assert prepared.name.startswith('conditioning-')
    cleaned, sr = sf.read(prepared)
    assert sr == SR and len(cleaned) == len(speech)
    assert np.max(np.abs(cleaned)) <= .89
    assert (tmp_path/'reference.wav').read_bytes() == original
    assert prepare_reference(tmp_path, 'off') == tmp_path/'reference.wav'


def test_mastering_caps_gain_and_does_not_shift_samples(tmp_path):
    speech, _ = noisy_speech_fixture()
    quiet = speech*.01
    source, output = tmp_path/'raw.wav', tmp_path/'out.wav'
    sf.write(source, quiet, SR, subtype='FLOAT')
    master_audio(source, output, SR, normalize=True)
    mastered, sr = sf.read(output)
    assert len(mastered) == len(quiet) and sr == SR
    assert np.std(mastered)/np.std(quiet) <= 10**(12.01/20)
    sf.write(source, speech*30, SR, subtype='FLOAT')
    master_audio(source, output, SR)
    limited, _ = sf.read(output)
    assert np.max(np.abs(limited)) < .842
    assert len(limited) == len(speech)


@pytest.mark.parametrize('kind', [None,'tenglish','hinglish','conversion'])
def test_cleaned_take_keeps_original_and_never_loads_a_model(kind, monkeypatch):
    identifier = store.uid(); directory = DATA/'jobs'/identifier; directory.mkdir()
    speech, noisy = noisy_speech_fixture()
    for name in ('reference.wav','chunk-00000.wav','output.wav'):
        sf.write(directory/name, noisy, SR, subtype='FLOAT')
    original = (directory/'output.wav').read_bytes()
    chunk_hash = hashlib.sha256((directory/'chunk-00000.wav').read_bytes()).digest()
    settings = {'language':'hi' if kind=='hinglish' else 'te' if kind=='tenglish' else 'en', 'speed':1,'normalize':False,'sentence_pause':.2,'paragraph_pause':.55,'seed':42}
    chunk = {'index':0,'status':'complete','paragraph':0,'sentence_end':True,'text':'Test speech.','start_frame':0,'end_frame':len(noisy)}
    store.put('jobs',{'id':identifier,'kind':kind,'profile_id':'test','profile_name':'Test','script':'Test speech.','status':'complete','settings':settings,'chunks':[chunk],'sample_rate':SR,'source_frames':len(noisy)})
    def forbidden(*args): raise AssertionError('Cleanup must not load or require a synthesis model.')
    monkeypatch.setattr(engine,'load',forbidden); monkeypatch.setattr(engine,'load_conversion',forbidden)
    monkeypatch.setattr(engine,'require_available',forbidden); monkeypatch.setattr(engine,'require_conversion',forbidden)
    monkeypatch.setattr(jobs.pool,'submit',lambda *args:None)
    client = TestClient(app,headers={'X-Voice-Studio':'local'})
    response = client.post(f'/api/jobs/{identifier}/cleanup',json={'cleanup':'balanced'})
    assert response.status_code == 201, response.text
    cleaned_id = response.json()['id']; assert cleaned_id != identifier
    jobs.run(cleaned_id)
    cleaned = store.get('jobs', cleaned_id)
    assert cleaned['status']=='complete', cleaned['error']
    assert cleaned['kind']==kind and cleaned['cleaned_from']==identifier
    assert (directory/'output.wav').read_bytes()==original
    assert hashlib.sha256((directory/'chunk-00000.wav').read_bytes()).digest()==chunk_hash
    assert client.get(f'/api/jobs/{cleaned_id}/before-cleanup').content==original
    assert client.get(f'/api/jobs/{cleaned_id}/audio/mp3').status_code==200
    assert sf.info(DATA/'jobs'/cleaned_id/'output.wav').frames==len(noisy)
    # An unavailable chunk fails before creating a new take.
    (directory/'chunk-00000.wav').unlink()
    assert client.post(f'/api/jobs/{identifier}/cleanup',json={'cleanup':'balanced'}).status_code==400
