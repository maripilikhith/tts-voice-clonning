import logging
import shutil
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import soundfile as sf

from . import store
from .audio import assemble
from .config import DATA
from .engine import engine
from .text import split_script

log = logging.getLogger(__name__)
pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix='voice-inference')
events = {}
lock = threading.RLock()
ACTIVE = {'queued', 'loading', 'generating', 'assembling', 'cancelling'}


def recover():
    for job in store.all_items('jobs'):
        if job['status'] in ACTIVE:
            store.patch('jobs', job['id'], status='interrupted', error='The application stopped during generation. Resume to reuse completed chunks.')


def public(job):
    job = dict(job)
    done = sum(c['status'] == 'complete' for c in job['chunks'])
    job['completed_chunks'] = done
    job['total_chunks'] = len(job['chunks'])
    job['progress'] = done/len(job['chunks']) if job['chunks'] else 0
    job['audio_url'] = f"/api/jobs/{job['id']}/audio/wav" if job['status'] == 'complete' else None
    return job


def create(profile, reference, script, settings):
    engine.require_available(settings.get('language', 'en'))
    chunks = split_script(script)
    if not chunks:
        raise ValueError('Enter a script before generating.')
    job = {'id': store.uid(), 'created_at': store.now(), 'profile_id': profile['id'], 'profile_name': profile['name'], 'reference_id': reference['id'], 'script': script, 'settings': settings, 'model': engine.for_language(settings.get('language', 'en')).model_id, 'status': 'queued', 'chunks': chunks, 'duration': None, 'error': None, 'eta_seconds': None}
    directory = DATA / 'jobs' / job['id']
    directory.mkdir()
    # A private reference snapshot makes retries reproducible after profile edits.
    shutil.copyfile(DATA / 'references' / reference['id'] / 'processed.wav', directory / 'reference.wav')
    store.put('jobs', job)
    submit(job['id'])
    return public(job)


def submit(identifier, paragraph=None):
    with lock:
        job = store.get('jobs', identifier)
        engine.require_available(job['settings'].get('language', 'en'))
        if identifier in events:
            raise ValueError('This generation is already running or queued.')
        if paragraph is not None:
            if not any(c['paragraph'] == paragraph for c in job['chunks']):
                raise ValueError('Paragraph not found.')
            for chunk in job['chunks']:
                if chunk['paragraph'] == paragraph:
                    chunk.update(status='pending', error=None, duration=None)
                    (DATA / 'jobs' / identifier / f"chunk-{chunk['index']:05d}.wav").unlink(missing_ok=True)
            job['settings']['seed'] = (job['settings']['seed'] + 1) % (2**32)
        for cached in (DATA / 'jobs' / identifier).glob('output-*.mp3'):
            cached.unlink()
        job.update(status='queued', error=None, eta_seconds=None)
        store.put('jobs', job)
        events[identifier] = threading.Event()
        pool.submit(run, identifier)


def cancel(identifier):
    with lock:
        event = events.get(identifier)
        if event:
            event.set()
            store.patch('jobs', identifier, status='cancelling', eta_seconds=None)


def run(identifier):
    event = events[identifier]
    directory = DATA / 'jobs' / identifier
    elapsed = []
    try:
        if event.is_set():
            store.patch('jobs', identifier, status='cancelled')
            return
        store.patch('jobs', identifier, status='loading')
        job = store.get('jobs', identifier)
        engine.load(job['settings'].get('language', 'en'))
        chunks = job['chunks']
        for chunk in chunks:
            if event.is_set():
                store.patch('jobs', identifier, status='cancelled', eta_seconds=None)
                return
            target = directory / f"chunk-{chunk['index']:05d}.wav"
            if chunk['status'] == 'complete' and target.exists():
                continue
            chunk.update(status='generating', error=None)
            store.patch('jobs', identifier, status='generating', chunks=chunks, active_chunk=chunk['index'])
            started = time.monotonic()
            try:
                audio = engine.generate(chunk['text'], directory / 'reference.wav', job['settings'], (job['settings']['seed'] + chunk['index']) % (2**32))
                temp = target.with_suffix('.partial.wav')
                # Retain model peaks until final mastering; don't clip float
                # samples merely because an intermediate chunk is written.
                sf.write(temp, audio, engine.sample_rate, subtype='FLOAT')
                temp.replace(target)
                elapsed.append(time.monotonic()-started)
                chunk.update(status='complete', duration=len(audio)/engine.sample_rate)
                remaining = sum(c['status'] != 'complete' for c in chunks)
                store.patch('jobs', identifier, chunks=chunks, eta_seconds=sum(elapsed)/len(elapsed)*remaining)
            except Exception as exc:
                chunk.update(status='failed', error=str(exc))
                store.patch('jobs', identifier, chunks=chunks)
                raise
        if event.is_set():
            store.patch('jobs', identifier, status='cancelled', eta_seconds=None)
            return
        store.patch('jobs', identifier, status='assembling', eta_seconds=None)
        duration = assemble(store.get('jobs', identifier), directory, engine.sample_rate)
        if event.is_set():
            store.patch('jobs', identifier, status='cancelled')
        else:
            store.patch('jobs', identifier, status='complete', duration=duration, finished_at=store.now(), sample_rate=engine.sample_rate, eta_seconds=0)
    except Exception as exc:
        log.exception('Generation %s failed', identifier)
        store.patch('jobs', identifier, status='failed', error=str(exc), eta_seconds=None)
    finally:
        with lock:
            events.pop(identifier, None)


def shutdown():
    for event in list(events.values()):
        event.set()
    pool.shutdown(wait=True, cancel_futures=True)
