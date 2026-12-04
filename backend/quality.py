"""Conservative, local speech cleanup. Never overwrites source recordings."""
import numpy as np
import soundfile as sf
from scipy.ndimage import gaussian_filter
from scipy.signal import butter, sosfiltfilt, stft, istft

LEVELS = {'off', 'balanced', 'strong'}
VERSION = 1


def clean_samples(audio, sample_rate, level='balanced'):
    """Reduce stationary noise using quiet frames, retaining bounded speech gain.

    Zero-phase rumble filtering and a smoothed spectral mask preserve alignment.
    Skip spectral subtraction without a sufficiently distinct quiet region.
    The gain floor avoids a hard gate and retains breaths and soft consonants.
    """
    if level not in LEVELS:
        raise ValueError('Choose off, balanced or strong audio cleanup.')
    audio = np.asarray(audio, dtype=np.float32)
    if audio.ndim != 1 or not np.isfinite(audio).all():
        raise ValueError('Audio cleanup needs finite mono samples.')
    if level == 'off' or len(audio) < 1024 or not np.any(audio):
        return audio.copy()
    filtered = sosfiltfilt(butter(2, 45, 'highpass', fs=sample_rate, output='sos'), audio)
    _, _, spectrum = stft(filtered, fs=sample_rate, nperseg=1024, noverlap=768, boundary='zeros')
    power = np.abs(spectrum)**2
    energy = np.sum(power, axis=0)
    # Exclude padding and digital silence from the estimated room-noise floor.
    eligible = (energy > max(1e-14, float(np.max(energy))*1e-8))
    eligible[:2] = False
    eligible[-2:] = False
    values = energy[eligible]
    if len(values) >= 12:
        quiet, speech = np.percentile(values, [15, 85])
        if speech > quiet*6.3:  # At least 8 dB separation; do not learn vowels as noise.
            noise_frames = eligible & (energy <= quiet)
            noise = np.mean(power[:, noise_frames], axis=1, keepdims=True)
            strength, floor = (1.15, .35) if level == 'balanced' else (1.5, .18)
            smooth_power = gaussian_filter(power, sigma=(.6, 1.2))
            gain = np.sqrt(np.maximum(0, 1-strength*noise/np.maximum(smooth_power, 1e-18)))
            gain = np.maximum(floor, gaussian_filter(gain, sigma=(1.2, 2)))
            _, filtered = istft(spectrum*gain, fs=sample_rate, nperseg=1024, noverlap=768, boundary=True)
    result = np.zeros(len(audio), dtype=np.float32)
    result[:min(len(result), len(filtered))] = filtered[:len(result)]
    return result


def smooth_edges(audio, sample_rate, milliseconds=8):
    audio = audio.copy()
    count = min(round(sample_rate*milliseconds/1000), len(audio)//2)
    if count:
        ramp = .5-.5*np.cos(np.linspace(0, np.pi, count))
        audio[:count] *= ramp
        audio[-count:] *= ramp[::-1]
    return audio


def prepare_reference(directory, level):
    """Condition from a cleaned, sensibly leveled copy; keep the voice snapshot."""
    source = directory/'reference.wav'
    if level == 'off':
        return source
    target = directory/f'conditioning-v{VERSION}.wav'
    if target.exists():
        return target
    audio, sr = sf.read(source, dtype='float32')
    audio = clean_samples(audio, sr, 'balanced')
    rms = float(np.sqrt(np.mean(audio.astype(np.float64)**2)))
    peak = float(np.max(np.abs(audio)))
    if rms > 1e-7 and peak > 0:
        # Reference conditioning has its own bounded gain, never hard clipping.
        audio *= min(10**(18/20), 10**(-23/20)/rms, .89/peak)
    temp = target.with_suffix('.partial.wav')
    sf.write(temp, smooth_edges(audio, sr), sr, subtype='FLOAT')
    temp.replace(target)
    return target
