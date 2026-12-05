"""One locally loaded model; no network calls during inference."""
import gc
import random
import threading
from pathlib import Path
from typing import Protocol

import numpy as np

from .config import MODELS, TELUGU_MODELS, TELUGU_RUNTIME
from .volt import VoltEngine


class InferenceEngine(Protocol):
    sample_rate: int
    def load(self) -> None: ...
    def generate(self, text: str, reference: Path, settings: dict, seed: int) -> np.ndarray: ...
    def unload(self) -> None: ...


class ChatterboxEngine:
    sample_rate = 24000
    model_id = 'chatterbox-english-0.1.2'
    languages = ['en']
    model_directory = MODELS
    required_files = ('ve.safetensors', 't3_cfg.safetensors', 's3gen.safetensors', 'tokenizer.json')
    setup_command = 'setup.bat'

    def __init__(self):
        self.model = None
        self.device = None
        self.state = 'unloaded'
        self.error = None
        self._reference = None
        self.lock = threading.RLock()

    def downloaded(self):
        return (self.model_directory / 'manifest.json').exists() and all((self.model_directory / f).is_file() for f in self.required_files)

    def _load_model(self):
        from chatterbox.tts import ChatterboxTTS
        return ChatterboxTTS.from_local(MODELS, device=self.device)

    def _synthesize(self, text, settings):
        return self.model.generate(text, exaggeration=settings['expressiveness'], cfg_weight=settings['cfg_weight'])

    def load(self):
        with self.lock:
            if self.model is not None:
                return
            self.state = 'loading'
            try:
                import torch
                if not self.downloaded():
                    raise RuntimeError(f'Model files are missing. Run {self.setup_command} to finish the download.')
                torch.set_num_threads(min(8, torch.get_num_threads()))
                requested = __import__('os').environ.get('VOICE_STUDIO_DEVICE', 'auto')
                self.device = 'cuda' if requested != 'cpu' and torch.cuda.is_available() else 'cpu'
                if self.device == 'cuda':
                    # This is a real kernel check, not just a device-name check.
                    a = torch.randn(32, 32, device='cuda')
                    (a @ a).sum().item()
                    del a
                self.model = self._load_model()
                self.sample_rate = self.model.sr
                if self.model.watermarker is None:
                    raise RuntimeError('The built-in Perth watermarker could not initialize.')
                self.state = 'ready'
                self.error = None
            except Exception as exc:
                self.model = None
                self.state = 'error'
                self.error = str(exc)
                raise

    def generate(self, text, reference, settings, seed):
        import torch
        with self.lock:
            self.load()
            random.seed(seed)
            np.random.seed(seed % (2**32))
            torch.manual_seed(seed)
            if self.device == 'cuda':
                torch.cuda.manual_seed_all(seed)
            try:
                # Upstream mixes dtypes inside S3Gen. Keep its tested FP32 path;
                # don't blindly cast the whole model to FP16.
                with torch.inference_mode():
                    ref_key = (str(reference), settings['expressiveness'])
                    if self._reference != ref_key:
                        self.model.prepare_conditionals(str(reference), exaggeration=settings['expressiveness'])
                        self._reference = ref_key
                    audio = self._synthesize(text, settings)
                    result = audio.squeeze().detach().cpu().numpy().astype(np.float32)
                if not np.isfinite(result).all() or len(result) < 100:
                    raise RuntimeError('The model returned invalid audio. Retry this chunk with a different seed.')
                return result
            except torch.cuda.OutOfMemoryError as exc:
                self.unload()
                raise RuntimeError('GPU memory is full. Close GPU-heavy apps, retry, or restart with VOICE_STUDIO_DEVICE=cpu. Completed chunks are saved.') from exc
            finally:
                if torch.cuda.is_available():
                    torch.cuda.empty_cache()

    def unload(self):
        with self.lock:
            self.model = None
            self._reference = None
            self.state = 'unloaded'
            gc.collect()
            try:
                import torch
                if torch.cuda.is_available():
                    torch.cuda.empty_cache()
            except ImportError:
                pass


class TeluguEngine(ChatterboxEngine):
    model_id = 'chatterbox-telugu-d4341468'
    languages = ['te']
    model_directory = TELUGU_MODELS
    required_files = ('ve.pt', 't3_mtl_te.safetensors', 's3gen.pt', 'grapheme_mtl_merged_expanded_v1.json', 'config.json')
    setup_command = 'setup-telugu.bat'
    language_id = 'te'

    def downloaded(self):
        return super().downloaded() and (TELUGU_RUNTIME / 'chatterbox' / 'mtl_tts.py').is_file()

    def _load_model(self):
        from .telugu_model import load_telugu_model
        return load_telugu_model(self.device)

    def _synthesize(self, text, settings):
        return self.model.generate(text, language_id=self.language_id, exaggeration=settings['expressiveness'], cfg_weight=settings['cfg_weight'])


class HindiEngine(TeluguEngine):
    """Use the retained Hindi vocabulary in the installed multilingual adaptation."""
    model_id = 'chatterbox-multilingual-hindi-d4341468'
    languages = ['hi']
    language_id = 'hi'


class ConversionEngine(ChatterboxEngine):
    model_id = 'chatterbox-voice-conversion-0.1.2'
    required_files = ('s3gen.safetensors',)

    def _load_model(self):
        from chatterbox.vc import ChatterboxVC
        return ChatterboxVC.from_local(MODELS, device=self.device)

    def convert(self, source, reference, seed):
        import torch
        with self.lock:
            self.load()
            random.seed(seed)
            np.random.seed(seed)
            torch.manual_seed(seed)
            try:
                with torch.inference_mode():
                    target = str(reference) if self._reference != str(reference) else None
                    result = self.model.generate(str(source), target_voice_path=target)
                    self._reference = str(reference)
                    return result.squeeze().detach().cpu().numpy().astype(np.float32)
            except torch.cuda.OutOfMemoryError as exc:
                self.unload()
                raise RuntimeError('GPU memory is full. Close GPU-heavy apps, then resume. Completed segments are saved.') from exc
            finally:
                if torch.cuda.is_available():
                    torch.cuda.empty_cache()


class EngineManager:
    """Route by saved job language; only one engine may occupy the GPU."""
    languages = ['en', 'te', 'hi']

    def __init__(self):
        self.engines = {'en': ChatterboxEngine(), 'te': TeluguEngine(), 'hi': HindiEngine()}
        self.language = 'en'
        self.mode = 'tts'
        self.conversion = ConversionEngine()
        self.volt = VoltEngine()
        self.backend = 'classic'
        self.lock = threading.RLock()

    @property
    def current(self):
        return self.conversion if self.mode == 'conversion' else self.for_language(self.language, self.backend)

    @property
    def model_id(self):
        return self.current.model_id

    @property
    def sample_rate(self):
        return self.current.sample_rate

    @property
    def device(self):
        return self.current.device

    @property
    def state(self):
        return self.current.state

    @property
    def error(self):
        return self.current.error

    def for_language(self, language, backend='classic'):
        if language not in self.engines:
            raise ValueError('Choose English, Telugu or Hindi.')
        if backend == 'volt':
            return self.volt
        if backend != 'classic':
            raise ValueError('Choose Classic or Volt as the voice engine.')
        return self.engines[language]

    def require_available(self, language, backend='classic'):
        selected = self.for_language(language, backend)
        if not selected.downloaded():
            name = {'en': 'English', 'te': 'Telugu', 'hi': 'Hindi multilingual'}[language]
            raise RuntimeError(f'{name} model is not installed. Run {selected.setup_command}, then try again.')

    def load(self, language='en', backend='classic'):
        with self.lock:
            self.require_available(language, backend)
            selected = self.for_language(language, backend)
            if self.current is not selected:
                self.current.unload()
            self.language, self.mode, self.backend = language, 'tts', backend
            self.current.load()

    def generate(self, text, reference, settings, seed):
        with self.lock:
            self.load(settings.get('language', 'en'), settings.get('engine', 'classic'))
            return self.current.generate(text, reference, settings, seed)

    def unload(self):
        with self.lock:
            self.current.unload()

    def require_conversion(self):
        if not self.conversion.downloaded():
            raise RuntimeError('Voice conversion needs the English acoustic model. Run setup.bat first.')

    def load_conversion(self):
        with self.lock:
            self.require_conversion()
            if self.mode != 'conversion':
                self.current.unload()
                self.mode = 'conversion'
            self.conversion.load()

    def convert(self, source, reference, seed):
        with self.lock:
            self.load_conversion()
            return self.conversion.convert(source, reference, seed)


engine = EngineManager()
