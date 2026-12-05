import json
import os
import re
import shutil
import subprocess
import threading
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import jobs, store
from .audio import decode_reference, ffmpeg, process_reference
from .config import DATA, MODELS, ROOT
from .engine import engine


@asynccontextmanager
async def lifespan(app):
    jobs.recover()
    yield
    jobs.shutdown()


app = FastAPI(title='Voice Studio', version='1.1.0', lifespan=lifespan)
origins = ['http://127.0.0.1:5173', 'http://localhost:5173', 'http://127.0.0.1:8765', 'http://localhost:8765']
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=['GET','POST','PATCH','DELETE'], allow_headers=['Content-Type','X-Voice-Studio'])
app.add_middleware(TrustedHostMiddleware, allowed_hosts=['127.0.0.1', 'localhost', 'testserver'])
export_lock = threading.Lock()


@app.middleware('http')
async def local_guard(request: Request, call_next):
    try:
        if int(request.headers.get('content-length', '0')) > 101*1024*1024:
            return JSONResponse({'detail': 'Upload exceeds the 100 MB limit.'}, status_code=413)
    except ValueError:
        return JSONResponse({'detail': 'Invalid content length.'}, status_code=400)
    origin = request.headers.get('origin')
    if origin and origin not in origins:
        return JSONResponse({'detail': 'Only the local Voice Studio interface may access this server.'}, status_code=403)
    if request.method in {'POST','PATCH','DELETE','PUT'} and request.headers.get('x-voice-studio') != 'local':
        return JSONResponse({'detail': 'Missing local client header.'}, status_code=403)
    response = await call_next(request)
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Referrer-Policy'] = 'no-referrer'
    return response


@app.exception_handler(ValueError)
async def value_error(request, exc):
    return JSONResponse({'detail': str(exc)}, status_code=400)


@app.exception_handler(RuntimeError)
async def runtime_error(request, exc):
    return JSONResponse({'detail': str(exc)}, status_code=503)


def find(kind, identifier):
    if not re.fullmatch(r'[a-f0-9]{32}', identifier):
        raise HTTPException(404, 'Item not found.')
    item = store.get(kind, identifier)
    if not item:
        raise HTTPException(404, 'Item not found.')
    return item


@app.get('/api/health')
def health():
    gpu = None
    try:
        report = json.loads((DATA / 'environment.json').read_text())
        gpu = {k: report.get(k) for k in ['gpu','cuda_runtime','cuda_available','torch','cuda_matrix_smoke','capability']}
    except (OSError, ValueError):
        pass
    models = {language: {'model': item.model_id, 'downloaded': item.downloaded(), 'state': item.state, 'error': item.error} for language, item in engine.engines.items()}
    models['conversion'] = {'model':engine.conversion.model_id, 'downloaded':engine.conversion.downloaded(), 'state':engine.conversion.state, 'error':engine.conversion.error}
    return {'application': 'voice-studio', 'status': 'ok', 'model': engine.model_id, 'model_state': engine.state, 'model_error': engine.error, 'device': engine.device, 'gpu': gpu, 'model_downloaded': models['en']['downloaded'], 'models': models, 'active_language': engine.language, 'active_engine': 'conversion' if engine.mode == 'conversion' else engine.backend, 'engines': {'volt': {'model': engine.volt.model_id, 'downloaded': engine.volt.downloaded(), 'state': engine.volt.state, 'error': engine.volt.error}}, 'ffmpeg': bool(shutil.which('ffmpeg')), 'languages': engine.languages, 'sample_rate': engine.sample_rate, 'data_directory': str(DATA), 'offline_inference': True}


@app.post('/api/model/load')
def load_model(language: Literal['en','te','hi'] = 'en', voice_engine: Literal['classic','volt'] = 'classic'):
    with jobs.lock:
        if jobs.events:
            raise HTTPException(409, 'The inference worker is busy.')
        engine.load(language, voice_engine)
    return health()


@app.post('/api/model/unload')
def unload_model():
    with jobs.lock:
        if jobs.events:
            raise HTTPException(409, 'Cancel or finish generation before unloading the model.')
        engine.unload()
    return health()


@app.post('/api/references', status_code=201)
def upload_reference(file: UploadFile = File(...)):
    extension = Path(file.filename or '').suffix.lower()
    if extension not in {'.wav','.mp3','.m4a','.flac','.ogg','.webm'}:
        raise HTTPException(415, 'Choose a WAV, MP3, M4A, FLAC or OGG audio file.')
    identifier = store.uid()
    directory = DATA / 'references' / identifier
    directory.mkdir()
    source = directory / ('original'+extension)
    try:
        size = 0
        with source.open('wb') as out:
            while block := file.file.read(1024*1024):
                size += len(block)
                if size > 100*1024*1024:
                    raise HTTPException(413, 'Reference recordings must be smaller than 100 MB.')
                out.write(block)
        info = decode_reference(source, directory/'decoded.wav')
        ref = {'id':identifier, 'name':Path(file.filename or 'Recording').name, 'original_extension':extension, 'created_at':store.now(), 'profile_id':None, 'processed':False, **info}
        store.put('references', ref)
        return ref
    except Exception:
        shutil.rmtree(directory)
        raise
    finally:
        file.file.close()


class ProcessReference(BaseModel):
    start: float = Field(0, ge=0)
    end: float | None = Field(None, gt=0)
    remove_dc: bool = True
    trim_silence: bool = False
    normalize: bool = False
    denoise: bool = False


@app.post('/api/references/{identifier}/process')
def preprocess(identifier: str, body: ProcessReference):
    ref = find('references', identifier)
    if ref['profile_id']:
        raise HTTPException(409, 'Upload a new reference to change a saved profile recording.')
    directory = DATA/'references'/identifier
    duration = process_reference(directory/'decoded.wav', directory/'processed.wav', body.start, body.end, body.model_dump())
    return store.patch('references', identifier, processed=True, processed_duration=duration, processing=body.model_dump())


@app.get('/api/references/{identifier}/audio/{variant}')
def reference_audio(identifier: str, variant: Literal['original','decoded','processed']):
    ref = find('references', identifier)
    filename = 'original'+ref['original_extension'] if variant == 'original' else variant+'.wav'
    path = DATA/'references'/identifier/filename
    if not path.exists():
        raise HTTPException(404, 'Audio not found.')
    return FileResponse(path)


@app.delete('/api/references/{identifier}')
def delete_reference(identifier: str):
    ref = find('references', identifier)
    if ref['profile_id']:
        raise HTTPException(409, 'Delete the voice profile to remove its saved recordings.')
    shutil.rmtree(DATA/'references'/identifier, ignore_errors=True)
    store.delete('references', identifier)
    return {'deleted': True}


class ProfileCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    reference_ids: list[str] = Field(min_length=1, max_length=20)
    consent: bool


class ProfilePatch(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=80)
    active_reference: str | None = None
    add_reference: str | None = None


@app.get('/api/profiles')
def profiles():
    return [{**p, 'languages':engine.languages, 'references':[store.get('references', r) for r in p['reference_ids']]} for p in store.all_items('profiles')]


@app.post('/api/profiles', status_code=201)
def save_profile(body: ProfileCreate):
    if not body.consent:
        raise HTTPException(400, 'Confirm that this is your voice or you have permission.')
    refs = [find('references', r) for r in body.reference_ids]
    if any(not r['processed'] or r['profile_id'] for r in refs):
        raise HTTPException(400, 'Process each new reference before saving the profile.')
    if not body.name.strip():
        raise ValueError('Enter a voice profile name.')
    profile = {'id':store.uid(), 'name':body.name.strip(), 'reference_ids':body.reference_ids, 'active_reference':body.reference_ids[0], 'created_at':store.now(), 'languages':engine.languages, 'model_configuration':{'model':engine.for_language('en').model_id}, 'consent_confirmed_at':store.now()}
    with store.LOCK:
        store.put('profiles', profile)
        for ref in refs:
            store.patch('references', ref['id'], profile_id=profile['id'])
    return profile


@app.patch('/api/profiles/{identifier}')
def update_profile(identifier: str, body: ProfilePatch):
    with store.LOCK:
        profile = find('profiles', identifier)
        if body.name is not None:
            if not body.name.strip():
                raise ValueError('Enter a voice profile name.')
            profile['name'] = body.name.strip()
        if body.add_reference:
            ref = find('references', body.add_reference)
            if not ref['processed'] or ref['profile_id']:
                raise ValueError('Process a new reference first.')
            if len(profile['reference_ids']) >= 20:
                raise ValueError('This profile already has 20 references.')
            profile['reference_ids'].append(ref['id'])
            store.patch('references', ref['id'], profile_id=identifier)
        if body.active_reference:
            if body.active_reference not in profile['reference_ids']:
                raise ValueError('This reference is not part of the profile.')
            profile['active_reference'] = body.active_reference
        return store.put('profiles', profile)


def remove_job(identifier):
    shutil.rmtree(DATA/'jobs'/identifier, ignore_errors=True)
    store.delete('jobs', identifier)


@app.delete('/api/profiles/{identifier}')
def delete_profile(identifier: str):
    profile = find('profiles', identifier)
    related = [j for j in store.all_items('jobs') if j['profile_id'] == identifier]
    if any(j['id'] in jobs.events for j in related):
        raise HTTPException(409, 'Finish or cancel this voice’s generations before deleting it.')
    for job in related:
        remove_job(job['id'])
    for ref in profile['reference_ids']:
        shutil.rmtree(DATA/'references'/ref, ignore_errors=True)
        store.delete('references', ref)
    store.delete('profiles', identifier)
    return {'deleted': True}


class Pronunciation(BaseModel):
    written: str = Field(min_length=1, max_length=80)
    spoken: str = Field(min_length=1, max_length=160)


class GenerationSettings(BaseModel):
    engine: Literal['classic','volt'] = 'classic'
    reference_text: str = Field('', max_length=2000)
    temperature: float = Field(.8, ge=.3, le=1.2)
    pronunciations: list[Pronunciation] = Field(default_factory=list, max_length=50)
    language: Literal['en','te','hi'] = 'en'
    cleanup: Literal['off','balanced','strong'] = 'balanced'
    speed: float = Field(1, ge=.5, le=2)
    expressiveness: float = Field(.5, ge=0, le=1)
    cfg_weight: float = Field(.5, ge=0, le=1)
    sentence_pause: float = Field(.25, ge=0, le=3)
    paragraph_pause: float = Field(.7, ge=0, le=5)
    seed: int = Field(42, ge=0, le=4294967295)
    normalize: bool = True


class GenerationCreate(BaseModel):
    preview: bool = False
    profile_id: str
    mode: Literal['studio','tenglish','hinglish'] = 'studio'
    reference_id: str | None = None
    script: str = Field(min_length=1, max_length=100000)
    settings: GenerationSettings = Field(default_factory=GenerationSettings)


@app.post('/api/jobs', status_code=201)
def generate(body: GenerationCreate):
    mixed_languages = {'tenglish': 'te', 'hinglish': 'hi'}
    settings = body.settings.model_copy(update={'language':mixed_languages[body.mode]}) if body.mode in mixed_languages else body.settings
    if settings.language == 'en' and re.search(r'[\u0c00-\u0c7f]', body.script):
        raise ValueError('Your script contains Telugu. Choose Telugu in the Language selector to generate Telugu speech.')
    if settings.language == 'en' and re.search(r'[\u0900-\u097f]', body.script):
        raise ValueError('Your script contains Hindi. Choose Hindi in the Language selector or use the Hinglish section.')
    profile = find('profiles', body.profile_id)
    ref_id = body.reference_id or profile['active_reference']
    if ref_id not in profile['reference_ids']:
        raise ValueError('Select a reference belonging to this voice profile.')
    if len(body.script.split()) > 12000:
        raise ValueError('Please split scripts longer than 12,000 words into separate projects.')
    return jobs.create(profile, find('references', ref_id), body.script, settings.model_dump(), kind=body.mode if body.mode in mixed_languages else None, preview=body.preview)


@app.get('/api/jobs')
def history():
    return [jobs.public(j) for j in store.all_items('jobs')]


@app.get('/api/jobs/{identifier}/quality')
def audio_quality(identifier: str):
    from .metering import measure_audio
    with jobs.lock:
        job = find('jobs', identifier)
        if job['status'] != 'complete' or identifier in jobs.events:
            raise HTTPException(409, 'Finish generation before measuring audio.')
        if job.get('audio_metrics') is None:
            metrics = measure_audio(DATA / 'jobs' / identifier / 'output.wav')
            store.patch('jobs', identifier, audio_metrics=metrics)
            return metrics
        return job['audio_metrics']


@app.post('/api/conversions', status_code=201)
def convert_voice(profile_id: str = Form(...), file: UploadFile = File(...), cleanup: Literal['off','balanced','strong'] = Form('balanced')):
    profile = find('profiles', profile_id)
    reference = find('references', profile['active_reference'])
    engine.require_conversion()
    extension = Path(file.filename or '').suffix.lower()
    if extension not in {'.wav','.mp3','.m4a','.flac','.ogg','.webm','.mp4','.mov','.mkv'}:
        raise HTTPException(415, 'Choose MP3, WAV, M4A, FLAC, OGG, MP4, MOV, MKV or WebM.')
    identifier = store.uid()
    directory = DATA/'jobs'/identifier
    directory.mkdir()
    try:
        size = 0
        source = directory/('original'+extension)
        with source.open('wb') as output:
            while block := file.file.read(1024*1024):
                size += len(block)
                if size > 100*1024*1024:
                    raise HTTPException(413, 'Reference media must be smaller than 100 MB.')
                output.write(block)
        decode_reference(source, directory/'source.wav')
        settings = GenerationSettings(normalize=False, cleanup=cleanup).model_dump()
        return jobs.create_conversion(identifier, profile, reference, Path(file.filename or 'Reference audio').name, settings)
    except Exception:
        # Only remove this new upload; existing recordings and jobs are untouched.
        if identifier not in jobs.events:
            shutil.rmtree(directory, ignore_errors=True)
            store.delete('jobs', identifier)
        raise
    finally:
        file.file.close()


@app.get('/api/jobs/{identifier}/source')
def conversion_source(identifier: str):
    job = find('jobs', identifier)
    if job.get('kind') != 'conversion':
        raise HTTPException(404, 'This generation has no source media.')
    return FileResponse(DATA/'jobs'/identifier/'source.wav', media_type='audio/wav')


@app.get('/api/jobs/{identifier}')
def get_job(identifier: str):
    return jobs.public(find('jobs', identifier))


class CleanupRequest(BaseModel):
    cleanup: Literal['balanced','strong'] = 'balanced'


@app.post('/api/jobs/{identifier}/cleanup', status_code=201)
def cleanup_job(identifier: str, body: CleanupRequest):
    find('jobs', identifier)
    return jobs.create_cleanup(identifier, body.cleanup)


@app.get('/api/jobs/{identifier}/before-cleanup')
def before_cleanup(identifier: str, download: bool = False):
    job = find('jobs', identifier)
    path = DATA/'jobs'/identifier/'before-cleanup.wav'
    if not job.get('cleaned_from') or not path.is_file():
        raise HTTPException(404, 'This take has no earlier cleanup comparison.')
    return FileResponse(path, media_type='audio/wav', filename=f'voice-studio-{identifier[:8]}-before-cleanup.wav' if download else None)


@app.post('/api/jobs/{identifier}/cancel')
def cancel_job(identifier: str):
    find('jobs', identifier)
    jobs.cancel(identifier)
    return get_job(identifier)


@app.post('/api/jobs/{identifier}/resume')
def resume_job(identifier: str):
    job = find('jobs', identifier)
    if job['status'] == 'complete':
        raise ValueError('This generation is complete. Create a new take or regenerate a paragraph.')
    jobs.submit(identifier)
    return get_job(identifier)


@app.post('/api/jobs/{identifier}/paragraphs/{paragraph}/regenerate')
def regenerate_paragraph(identifier: str, paragraph: int):
    find('jobs', identifier)
    jobs.submit(identifier, paragraph=paragraph)
    return get_job(identifier)


@app.delete('/api/jobs/{identifier}')
def delete_job(identifier: str):
    find('jobs', identifier)
    if identifier in jobs.events:
        raise HTTPException(409, 'Wait for cancellation or completion before deleting this generation.')
    remove_job(identifier)
    return {'deleted': True}


@app.get('/api/jobs/{identifier}/audio/{format}')
def export(identifier: str, format: Literal['wav','mp3','srt'], bitrate: int = 192, download: bool = False):
    if bitrate not in {128,192,256,320}:
        raise HTTPException(422, 'MP3 bitrate must be 128, 192, 256 or 320 kbps.')
    job = find('jobs', identifier)
    if job['status'] != 'complete':
        raise HTTPException(409, 'Finish generation before exporting.')
    directory = DATA/'jobs'/identifier
    path = directory/'output.wav'
    if format == 'mp3':
        path = directory/f'output-{bitrate}.mp3'
        with export_lock:
            if not path.exists():
                temp = directory/f'output-{bitrate}.partial.mp3'
                ffmpeg(['-i', directory/'output.wav', '-codec:a', 'libmp3lame', '-b:a', f'{bitrate}k', '-ar', str(job['sample_rate']), temp], timeout=600)
                temp.replace(path)
    elif format == 'srt':
        if job.get('kind') == 'conversion':
            raise HTTPException(400, 'Voice conversion follows audio directly and does not create a transcript or subtitles.')
        path = directory/'estimated.srt'
    return FileResponse(path, media_type={'wav':'audio/wav','mp3':'audio/mpeg','srt':'text/plain'}[format], filename=f"voice-studio-{identifier[:8]}{'-estimated' if format == 'srt' else ''}.{format}" if download else None)


@app.post('/api/shutdown')
def shutdown():
    server = getattr(app.state, 'server', None)
    if server is None:
        raise HTTPException(409, 'Start the application through start.bat for managed shutdown.')
    for identifier in list(jobs.events):
        jobs.cancel(identifier)
    server.should_exit = True
    return {'status': 'stopping', 'message': 'Finishing the current chunk, then shutting down.'}


# Keep all API routes before this catch-all frontend mount.
# Production build is served from the same localhost process. Vite is used in dev.
if (ROOT/'frontend'/'dist').exists():
    app.mount('/', StaticFiles(directory=ROOT/'frontend'/'dist', html=True), name='frontend')
