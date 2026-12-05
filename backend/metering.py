"""Technical delivery measurements, never a claim of perceptual voice quality."""
import json
import math
import shutil
import subprocess

import numpy as np
import soundfile as sf


def measure_audio(path):
    info = sf.info(path)
    result = subprocess.run([shutil.which('ffmpeg'), '-hide_banner', '-nostdin', '-i', str(path),
        '-af', 'loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json', '-f', 'null', '-'],
        capture_output=True, timeout=180)
    log = result.stderr.decode(errors='replace')
    if result.returncode:
        raise RuntimeError('Audio metering failed. The saved audio is still available.')
    stats = json.loads(log[log.rfind('{'):log.rfind('}')+1])
    def number(key):
        value = float(stats[key])
        return round(value, 1) if math.isfinite(value) else None
    squares = peak = count = clipped = 0
    for block in sf.blocks(path, blocksize=65536, dtype='float32'):
        squares += float(np.sum(block.astype(np.float64)**2))
        peak = max(peak, float(np.max(np.abs(block))))
        clipped += int(np.count_nonzero(np.abs(block) >= .999))
        count += block.size
    lufs, true_peak = number('input_i'), number('input_tp')
    warnings = []
    if clipped:
        warnings.append('Clipping detected. Lower the level or generate a new take.')
    if true_peak is not None and true_peak > -1:
        warnings.append('Limited peak headroom. Keep peaks below -1 dBTP before lossy export.')
    if lufs is None or lufs < -24:
        warnings.append('Quiet output. Check the reference recording and audition before publishing.')
    return {'integrated_lufs': lufs, 'true_peak_dbtp': true_peak, 'range_lu': number('input_lra'),
            'rms_dbfs': round(10 * math.log10(squares / count), 1) if squares and count else None,
            'sample_peak_dbfs': round(20 * math.log10(peak), 1) if peak else None,
            'clipped_samples': clipped, 'sample_rate': info.samplerate, 'bit_depth': info.subtype,
            'duration': info.duration, 'warnings': warnings}
