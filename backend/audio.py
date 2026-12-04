import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf

from .quality import clean_samples, smooth_edges

DEMUXERS = {'.wav':'wav','.mp3':'mp3','.m4a':'mov','.flac':'flac','.ogg':'ogg','.webm':'matroska', '.mp4':'mov', '.mov':'mov', '.mkv':'matroska'}


def input_demuxer(path):
    try:
        return DEMUXERS[Path(path).suffix.lower()]
    except KeyError:
        raise ValueError('Unsupported audio container.')


def ffmpeg(arguments, timeout=180):
    exe = shutil.which('ffmpeg')
    if not exe:
        raise ValueError('FFmpeg was not found. Install FFmpeg and restart Voice Studio.')
    result = subprocess.run([exe, '-hide_banner', '-loglevel', 'error', '-nostdin', '-y', *map(str, arguments)], capture_output=True, timeout=timeout)
    if result.returncode:
        raise ValueError('Audio conversion failed: ' + result.stderr.decode(errors='replace')[-1000:])


def inspect_audio(path):
    probe = shutil.which('ffprobe')
    if not probe:
        raise ValueError('FFprobe is missing from the FFmpeg installation.')
    # Force a supported audio container so an uploaded playlist cannot ask
    # FFmpeg to read unrelated local files through its concat demuxer.
    result = subprocess.run([probe, '-v', 'error', '-protocol_whitelist', 'file,pipe', '-f', input_demuxer(path), '-show_entries', 'format=duration:stream=sample_rate,codec_type', '-of', 'json', str(path)], capture_output=True, timeout=30)
    if result.returncode:
        raise ValueError('This file is not a readable audio recording.')
    info = json.loads(result.stdout)
    streams = [s for s in info.get('streams', []) if s.get('codec_type') == 'audio']
    if not streams:
        raise ValueError('No audio stream was found in this file.')
    # MediaRecorder WebM streams commonly omit container duration. Decode them
    # with a hard time bound, then derive duration from actual audio frames.
    raw_duration = info.get('format', {}).get('duration')
    duration = float(raw_duration) if raw_duration not in (None, 'N/A') else None
    if duration is not None and (duration <= 0 or duration > 600):
        raise ValueError('Reference recordings must be between 1 second and 10 minutes.')
    return {'duration': duration, 'sample_rate': int(streams[0].get('sample_rate', 0)), 'size': Path(path).stat().st_size}


def decode_reference(source, dest):
    info = inspect_audio(source)
    ffmpeg(['-protocol_whitelist', 'file,pipe', '-f', input_demuxer(source), '-i', source, '-vn', '-t', '601', '-ac', '1', '-ar', '24000', '-c:a', 'pcm_f32le', dest])
    audio, sr = sf.read(dest, dtype='float32')
    if len(audio) < sr:
        raise ValueError('Please provide at least one second of audio.')
    if len(audio) > 600*sr:
        raise ValueError('Reference recordings must be no longer than 10 minutes.')
    info['duration'] = len(audio)/sr
    windows = [np.sqrt(np.mean(a*a)) for a in np.array_split(audio, max(1, len(audio)//(sr//10)))]
    silence = float(np.mean(np.array(windows) < 0.005))
    clipping = float(np.mean(np.abs(audio) >= .999))
    warnings = []
    if len(audio)/sr < 6:
        warnings.append('A clean 6–15 second reference usually gives better voice similarity.')
    if len(audio)/sr > 30:
        warnings.append('Trim to a representative 6–30 seconds. Chatterbox uses the first 6 seconds for speech prompting and first 10 seconds for acoustic context.')
    if clipping > .001:
        warnings.append('Clipping detected. Try a lower microphone gain.')
    if silence > .35:
        warnings.append('Excessive silence detected. Trim the recording before saving.')
    if np.sqrt(np.mean(audio*audio)) < .01:
        warnings.append('This recording is very quiet. Move closer to your microphone.')
    info.update(warnings=warnings, silence_ratio=silence, clipping_ratio=clipping, processed_sample_rate=sr)
    return info


def process_reference(source, dest, start, end, options):
    audio, sr = sf.read(source, dtype='float32')
    end = min(end if end is not None else len(audio)/sr, len(audio)/sr)
    if start < 0 or end-start < 1 or end-start > 30:
        raise ValueError('Select a reference between 1 and 30 seconds (6–15 seconds recommended).')
    audio = audio[int(start*sr):int(end*sr)]
    if options.get('remove_dc'):
        audio = audio - np.mean(audio)
    if options.get('trim_silence'):
        import librosa
        audio, _ = librosa.effects.trim(audio, top_db=35)
    if len(audio) < sr:
        raise ValueError('Too little speech remains after trimming. Choose another section.')
    sf.write(dest, audio, sr, subtype='PCM_24')
    filters = []
    if options.get('denoise'):
        filters.append('afftdn=nr=6:nf=-45')
    if options.get('normalize'):
        filters.append('loudnorm=I=-20:TP=-2:LRA=11')
    if filters:
        temp = dest.with_suffix('.processing.wav')
        ffmpeg(['-i', dest, '-af', ','.join(filters), '-ar', str(sr), '-c:a', 'pcm_s24le', temp])
        temp.replace(dest)
    return float(sf.info(dest).duration)


def srt_time(seconds):
    millis = round(seconds*1000)
    return f'{millis//3600000:02}:{millis//60000%60:02}:{millis//1000%60:02},{millis%1000:03}'


def master_audio(source, destination, sample_rate, speed=1, normalize=False):
    """One consistent gain for the entire take; no automatic noise-floor pumping."""
    filters = [f'atempo={speed}'] if speed != 1 else []
    if normalize:
        analysis = subprocess.run([shutil.which('ffmpeg'), '-hide_banner', '-nostdin', '-i', str(source), '-af', ','.join(filters+['loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json']), '-f', 'null', '-'], capture_output=True, timeout=600)
        log = analysis.stderr.decode(errors='replace')
        try:
            stats = json.loads(log[log.rfind('{'):log.rfind('}')+1])
            loudness, peak = float(stats['input_i']), float(stats['input_tp'])
            # Do not turn a very quiet, noisy take into a loud noisy take.
            gain = min(12, -16-loudness, -1.5-peak) if np.isfinite([loudness, peak]).all() else 0
            filters.append(f'volume={gain:.6f}dB')
        except (ValueError, KeyError):
            raise ValueError('Loudness measurement failed; retry with normalization disabled.')
    # Disable the limiter's automatic makeup gain; compensate its lookahead delay.
    filters.append('alimiter=limit=0.841395:attack=5:release=80:level=false:latency=true')
    ffmpeg(['-i', source, '-af', ','.join(filters), '-ar', str(sample_rate), '-c:a', 'pcm_s24le', destination], timeout=600)


def assemble(job, directory, sample_rate):
    """Stream chunks to disk to bound RAM even for an hour of narration."""
    settings = job['settings']
    joined = directory / 'joined.wav'
    timeline, position = [], 0.0
    with sf.SoundFile(joined, 'w', samplerate=sample_rate, channels=1, subtype='FLOAT') as output:
        for chunk in job['chunks']:
            audio, sr = sf.read(directory / f"chunk-{chunk['index']:05d}.wav", dtype='float32')
            if sr != sample_rate:
                raise ValueError('Unexpected chunk sample rate; regenerate this job.')
            audio = smooth_edges(clean_samples(audio, sr, settings.get('cleanup', 'off')), sr)
            output.write(audio)
            timeline.append((position/settings['speed'], (position+len(audio)/sr)/settings['speed'], chunk['text']))
            position += len(audio)/sr
            if chunk['index'] < len(job['chunks'])-1:
                pause = settings['paragraph_pause'] if chunk.get('paragraph_end') else settings['sentence_pause'] if chunk['sentence_end'] else .04
                output.write(np.zeros(round(sr*pause), dtype=np.float32))
                position += pause
    final = directory / 'output.wav'
    temp = directory / 'output.partial.wav'
    master_audio(joined, temp, sample_rate, settings['speed'], settings['normalize'])
    temp.replace(final)
    joined.unlink(missing_ok=True)
    subtitle = '\n\n'.join(f'{i+1}\n{srt_time(start)} --> {srt_time(end)}\n{text}' for i, (start,end,text) in enumerate(timeline))
    (directory / 'estimated.srt').write_text(subtitle+'\n', encoding='utf-8')
    return sf.info(final).duration
