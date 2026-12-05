import logging
import copy
import shutil
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import soundfile as sf

from . import store
from .audio import assemble
from .config import DATA
from .engine import engine
from .text import split_script, apply_pronunciations
from .conversion import speech_chunks, write_source_chunk, fit_chunk, assemble_conversion
from .quality import LEVELS, VERSION, prepare_reference
from .metering import measure_audio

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


def create(profile, reference, script, settings, kind=None, preview=False):
    backend = settings.get('engine', 'classic')
    engine.require_available(settings.get('language', 'en'), backend)
    spoken = apply_pronunciations(script, settings.get('pronunciations', []))
    if len(spoken) > 150000:
        raise ValueError('The pronunciation rules expanded the script too much. Split it into shorter projects.')
    chunks = split_script(spoken)
    if preview:
        chunks = chunks[:1]
    if not chunks:
        raise ValueError('Enter a script before generating.')
    job = {'id': store.uid(), 'created_at': store.now(), 'profile_id': profile['id'], 'profile_name': profile['name'], 'reference_id': reference['id'], 'script': script, 'spoken_script': spoken, 'is_preview': preview, 'settings': settings, 'model': engine.for_language(settings.get('language', 'en'), backend).model_id, 'status': 'queued', 'chunks': chunks, 'duration': None, 'error': None, 'eta_seconds': None}
    if kind:
        job['kind'] = kind
    directory = DATA / 'jobs' / job['id']
    directory.mkdir()
    # A private reference snapshot makes retries reproducible after profile edits.
    shutil.copyfile(DATA / 'references' / reference['id'] / 'processed.wav', directory / 'reference.wav')
    store.put('jobs', job)
    submit(job['id'])
    return public(job)


def create_conversion(identifier, profile, reference, name, settings):
    engine.require_conversion()
    directory = DATA/'jobs'/identifier
    chunks, frames = speech_chunks(directory/'source.wav')
    job = {'id':identifier, 'kind':'conversion', 'created_at':store.now(),
           'profile_id':profile['id'], 'profile_name':profile['name'], 'reference_id':reference['id'],
           'script':'', 'source_name':name, 'source_frames':frames, 'source_duration':frames/24000,
           'settings':settings, 'model':engine.conversion.model_id, 'status':'queued',
           'chunks':chunks, 'duration':None, 'error':None, 'eta_seconds':None}
    shutil.copyfile(DATA/'references'/reference['id']/'processed.wav', directory/'reference.wav')
    store.put('jobs', job)
    submit(identifier)
    return public(job)


def needs_inference(job, directory):
    return any(c['status'] != 'complete' or not (directory/f"chunk-{c['index']:05d}.wav").is_file() for c in job['chunks'])


def create_cleanup(identifier, level):
    """Make a new take from raw cached chunks; retain the previous WAV and job."""
    if level not in LEVELS or level == 'off':
        raise ValueError('Choose balanced or strong audio cleanup.')
    with lock:
        original = store.get('jobs', identifier)
        source = DATA/'jobs'/identifier
        if not original or original['status'] != 'complete' or identifier in events:
            raise ValueError('Finish generation before cleaning up this audio.')
        if not original.get('chunks') or needs_inference(original, source):
            raise ValueError('The original speech chunks are missing. Generate a new take to use cleanup.')
        job = copy.deepcopy(original)
        job.update(id=store.uid(), created_at=store.now(), cleaned_from=identifier,
                   cleanup_version=VERSION, status='queued', duration=None, error=None, eta_seconds=None)
        job.pop('finished_at', None)
        job.pop('audio_metrics', None)
        job['settings']['cleanup'] = level
        directory = DATA/'jobs'/job['id']
        directory.mkdir()
        try:
            for name in ['reference.wav', 'source.wav', *[f"chunk-{c['index']:05d}.wav" for c in job['chunks']]]:
                if (source/name).is_file():
                    shutil.copyfile(source/name, directory/name)
            shutil.copyfile(source/'output.wav', directory/'before-cleanup.wav')
            store.put('jobs', job)
            submit(job['id'])
        except Exception:
            shutil.rmtree(directory, ignore_errors=True)
            store.delete('jobs', job['id'])
            raise
    return public(job)


def submit(identifier, paragraph=None):
    with lock:
        job = store.get('jobs', identifier)
        conversion = job.get('kind') == 'conversion'
        if identifier in events:
            raise ValueError('This generation is already running or queued.')
        if paragraph is not None or needs_inference(job, DATA/'jobs'/identifier):
            if conversion:
                engine.require_conversion()
            else:
                engine.require_available(job['settings'].get('language', 'en'), job['settings'].get('engine', 'classic'))
        if paragraph is not None:
            if conversion:
                raise ValueError('Voice conversions use audio segments, not text paragraphs. Start a new conversion for a new take.')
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
        job.pop('audio_metrics', None)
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
        conversion = job.get('kind') == 'conversion'
        sample_rate = job.get('sample_rate', 24000)
        reference = directory/'reference.wav'
        cleanup = job['settings'].get('cleanup', 'off')
        if needs_inference(job, directory):
            reference = prepare_reference(directory, cleanup)
            if conversion:
                engine.load_conversion()
            else:
                engine.load(job['settings'].get('language', 'en'), job['settings'].get('engine', 'classic'))
            sample_rate = engine.sample_rate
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
                seed = (job['settings']['seed'] + chunk['index']) % (2**32)
                if conversion:
                    source = write_source_chunk(directory, chunk, 'balanced' if cleanup != 'off' else 'off')
                    audio = engine.convert(source, reference, seed)
                    fit_chunk(audio, target, chunk['end_frame']-chunk['start_frame'])
                else:
                    audio = engine.generate(chunk['text'], reference, job['settings'], seed)
                    temp = target.with_suffix('.partial.wav')
                    # Keep model peaks until final mastering.
                    sf.write(temp, audio, sample_rate, subtype='FLOAT')
                    temp.replace(target)
                elapsed.append(time.monotonic()-started)
                chunk.update(status='complete', duration=sf.info(target).duration)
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
        saved = store.get('jobs', identifier)
        duration = assemble_conversion(saved, directory) if conversion else assemble(saved, directory, sample_rate)
        try:
            store.patch('jobs', identifier, audio_metrics=measure_audio(directory / 'output.wav'))
        except Exception:
            log.warning('Audio metrics unavailable for %s; output is retained.', identifier, exc_info=True)
        if event.is_set():
            store.patch('jobs', identifier, status='cancelled')
        else:
            store.patch('jobs', identifier, status='complete', duration=duration, finished_at=store.now(), sample_rate=sample_rate, eta_seconds=0, cleanup_version=VERSION)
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
    engine.unload()
