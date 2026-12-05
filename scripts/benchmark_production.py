"""Local end-to-end smoke benchmark; audio and voice identity stay on this PC."""
import argparse
import hashlib
import json
from pathlib import Path
import time

import httpx
import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[1]
CASES = [
    ('en', 'studio', 'Welcome to Voice Studio, where your ideas become a natural conversation.'),
    ('te', 'studio', 'నమస్కారం, మన కొత్త కథను సహజంగా చెప్పుకుందాం.'),
    ('hi', 'studio', 'नमस्ते, आज हम अपनी नई कहानी को एक सहज आवाज़ में सुनेंगे।'),
    ('te', 'tenglish', 'ఈ రోజు మన new project కోసం ఒక short preview తయారు చేద్దాం.'),
    ('hi', 'hinglish', 'आज हम अपने new project के लिए एक short preview तैयार करेंगे।'),
]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--profile-id', required=True)
    parser.add_argument('--engine', choices=['classic', 'volt'], required=True)
    args = parser.parse_args()
    output = ROOT / 'data' / 'research' / f'benchmark-{args.engine}.json'
    output.parent.mkdir(exist_ok=True)
    client = httpx.Client(base_url='http://127.0.0.1:8765/api',
        headers={'X-Voice-Studio': 'local'}, timeout=120)
    profiles = client.get('/profiles').json()
    profile = next(p for p in profiles if p['id'] == args.profile_id)
    reference = ROOT / 'data' / 'references' / profile['active_reference'] / 'processed.wav'
    digest = hashlib.sha256(reference.read_bytes()).hexdigest()
    results = []
    for language, mode, script in CASES:
        start = time.monotonic()
        response = client.post('/jobs', json={'profile_id': args.profile_id, 'script': script,
            'mode': mode, 'settings': {'engine': args.engine, 'language': language,
            'seed': 42, 'cleanup': 'balanced', 'temperature': .8}})
        response.raise_for_status()
        job = response.json()
        print(json.dumps({'engine': args.engine, 'language': language, 'mode': mode, 'job': job['id']}), flush=True)
        previous = None
        while time.monotonic() - start < 1800:
            response = client.get('/jobs/' + job['id']); response.raise_for_status(); job = response.json()
            state = (job['status'], job['completed_chunks'])
            if state != previous:
                print(str(state), flush=True); previous = state
            if job['status'] == 'complete': break
            if job['status'] in {'failed', 'cancelled', 'interrupted'}:
                raise RuntimeError(job.get('error') or job['status'])
            time.sleep(2)
        else:
            raise TimeoutError('Job is still running; inspect it in the studio.')
        audio, rate = sf.read(ROOT / 'data' / 'jobs' / job['id'] / 'output.wav')
        assert rate == 24000 and len(audio) > rate and np.isfinite(audio).all()
        assert np.max(np.abs(audio)) < .9 and np.sqrt(np.mean(audio**2)) > .003
        for format in ['wav', 'mp3', 'srt']:
            response = client.get(f"/jobs/{job['id']}/audio/{format}"); response.raise_for_status()
        assert hashlib.sha256(reference.read_bytes()).hexdigest() == digest
        seconds = round(time.monotonic() - start, 2)
        report = {'job_id': job['id'], 'engine': args.engine, 'language': language, 'mode': mode,
            'duration': job['duration'], 'elapsed_seconds': seconds,
            'real_time_factor': round(seconds / job['duration'], 2),
            'device': client.get('/health').json()['device'], 'metrics': job.get('audio_metrics'),
            'exports': 'WAV, MP3, SRT passed', 'original_reference_unchanged': True}
        results.append(report)
        output.write_text(json.dumps(results, indent=2), encoding='utf-8')
        print(json.dumps(report), flush=True)


if __name__ == '__main__':
    main()
