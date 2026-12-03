"""Speech-to-speech preparation and assembly on the source recording's timeline."""
import numpy as np
import soundfile as sf

from .audio import ffmpeg

SAMPLE_RATE = 24000


def speech_chunks(path):
    audio, sr = sf.read(path, dtype='float32')
    if sr != SAMPLE_RATE or audio.ndim != 1:
        raise ValueError('Decode the reference audio before conversion.')
    hop = sr // 50  # 20 ms analysis; retain 80 ms of context around speech.
    rms = np.array([np.sqrt(np.mean(audio[i:i+hop]**2)) for i in range(0, len(audio), hop)])
    threshold = max(.001, float(np.max(rms)) * .018)
    voiced = rms > threshold
    intervals = []
    for index in np.flatnonzero(voiced):
        start, end = max(0, int(index*hop)-int(.08*sr)), min(len(audio), int((index+1)*hop)+int(.08*sr))
        if intervals and start-intervals[-1][1] < .2*sr:
            intervals[-1][1] = end
        else:
            intervals.append([start, end])
    if not intervals:
        raise ValueError('No clear speech was detected. Choose a recording with audible speech.')
    chunks = []
    for start, end in intervals:
        while end-start > 15*sr:
            # Prefer a quiet boundary, rather than cutting a long passage at a fixed second.
            first, last = (start+12*sr)//hop, (start+15*sr)//hop
            split = int((first+np.argmin(rms[first:last]))*hop)
            chunks.append((start, split))
            start = split
        if end > start:
            chunks.append((start, end))
    return [dict(index=i, start_frame=start, end_frame=end, paragraph=i, text='',
                 status='pending', duration=None, error=None) for i, (start, end) in enumerate(chunks)], len(audio)


def write_source_chunk(directory, chunk):
    with sf.SoundFile(directory/'source.wav') as source:
        source.seek(chunk['start_frame'])
        samples = source.read(chunk['end_frame']-chunk['start_frame'], dtype='float32')
    path = directory/'segment.wav'
    sf.write(path, samples, SAMPLE_RATE, subtype='FLOAT')
    return path


def fit_chunk(audio, target, frames):
    """Fit only speech to its original slot; never shorten the pauses between slots."""
    if not np.isfinite(audio).all() or len(audio) < 100:
        raise ValueError('The conversion engine returned invalid audio.')
    raw, fitted = target.with_suffix('.raw.wav'), target.with_suffix('.fitted.wav')
    sf.write(raw, audio, SAMPLE_RATE, subtype='FLOAT')
    ratio = len(audio)/frames
    filters = []
    while ratio > 2:
        filters.append('atempo=2')
        ratio /= 2
    while ratio < .5:
        filters.append('atempo=0.5')
        ratio *= 2
    filters.extend([f'atempo={ratio:.9f}', f'apad=whole_len={frames}', f'atrim=end_sample={frames}'])
    try:
        ffmpeg(['-i', raw, '-af', ','.join(filters), '-c:a', 'pcm_f32le', fitted])
        fitted.replace(target)
    finally:
        raw.unlink(missing_ok=True)
        fitted.unlink(missing_ok=True)


def assemble_conversion(job, directory):
    temp = directory/'output.partial.wav'
    cursor = 0
    with sf.SoundFile(temp, 'w', samplerate=SAMPLE_RATE, channels=1, subtype='PCM_24') as output:
        for chunk in job['chunks']:
            output.write(np.zeros(chunk['start_frame']-cursor, dtype=np.float32))
            audio, sr = sf.read(directory/f"chunk-{chunk['index']:05d}.wav", dtype='float32')
            if sr != SAMPLE_RATE or len(audio) != chunk['end_frame']-chunk['start_frame']:
                raise ValueError('A saved conversion segment has the wrong duration. Regenerate it.')
            fade = min(120, len(audio)//2)
            if fade:
                audio[:fade] *= np.linspace(0, 1, fade)
                audio[-fade:] *= np.linspace(1, 0, fade)
            # Preserve model watermarking; only limit peaks for PCM export.
            peak = float(np.max(np.abs(audio)))
            if peak > .98:
                audio *= .98/peak
            output.write(audio)
            cursor = chunk['end_frame']
        output.write(np.zeros(job['source_frames']-cursor, dtype=np.float32))
    temp.replace(directory/'output.wav')
    (directory/'segment.wav').unlink(missing_ok=True)
    return job['source_frames']/SAMPLE_RATE
