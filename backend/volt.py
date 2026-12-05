"""A supervised, local-only voice engine with an isolated dependency runtime."""
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import tempfile
import threading

import soundfile as sf

from .config import DATA, ROOT


class VoltEngine:
    sample_rate = 24000
    model_id = 'volt-tts-57319e57'
    setup_command = 'setup-volt.bat'
    languages = ['en', 'te', 'hi']

    def __init__(self):
        self.process = None
        self.state = 'unloaded'
        self.error = self.device = None
        self.lock = threading.RLock()
        self._log = None

    def downloaded(self):
        root = ROOT / 'models' / 'volt'
        return ((root / 'manifest.json').is_file()
                and all((root / f).is_file() for f in ['model.safetensors', 'config.json',
                    'tokenizer.json', 'speech_tokenizer/model.safetensors'])
                and (ROOT / '.runtime' / 'volt' / 'qwen_tts' / '__init__.py').is_file())

    def _request(self, body, timeout=600):
        if not self.process or self.process.poll() is not None:
            raise RuntimeError('The Volt worker stopped. Resume the job to restart it; saved chunks are safe.')
        try:
            self.process.stdin.write(json.dumps(body) + '\n')
            self.process.stdin.flush()
            response = self.responses.get(timeout=timeout)
            if response is None:
                raise RuntimeError('The Volt worker exited. Check data/volt-worker.log and resume the job.')
            result = json.loads(response)
            if not result.get('ok'):
                raise RuntimeError(result.get('error', 'Voice generation failed.'))
            return result
        except queue.Empty as exc:
            self.unload()
            raise RuntimeError('Volt timed out. Saved chunks are safe. Resume or choose Classic.') from exc
        except (BrokenPipeError, OSError, ValueError) as exc:
            self.unload()
            raise RuntimeError('The voice worker lost its connection. Resume to restart it.') from exc

    def load(self):
        with self.lock:
            if self.process and self.process.poll() is None and self.state == 'ready':
                return
            self.unload()
            if not self.downloaded():
                raise RuntimeError('Volt is not installed. Run setup-volt.bat or choose Classic.')
            self.state = 'loading'
            try:
                self._log = (DATA / 'volt-worker.log').open('a', encoding='utf-8')
                self.process = subprocess.Popen([sys.executable, '-X', 'utf8', '-u',
                    str(ROOT / 'backend' / 'volt_worker.py')], cwd=ROOT,
                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self._log,
                    text=True, encoding='utf-8', env={**os.environ, 'PYTHONUTF8': '1'},
                    creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
                self.responses = queue.Queue()
                process, responses = self.process, self.responses
                def read_responses():
                    try:
                        for line in process.stdout:
                            responses.put(line)
                    finally:
                        responses.put(None)
                threading.Thread(target=read_responses, daemon=True).start()
                info = self._request({'action': 'load'})
                self.device = info['device']
                self.sample_rate = info['sample_rate']
                self.state, self.error = 'ready', None
            except Exception as exc:
                self.unload()
                self.state, self.error = 'error', str(exc)
                raise

    def generate(self, text, reference, settings, seed):
        with self.lock:
            self.load()
            handle, filename = tempfile.mkstemp(suffix='.wav', prefix='volt-', dir=DATA / 'tmp')
            os.close(handle)
            try:
                self._request({'action': 'generate', 'text': text, 'reference': str(reference),
                    'reference_text': settings.get('reference_text', ''),
                    'language': settings.get('language', 'en'), 'seed': seed,
                    'temperature': settings.get('temperature', .8), 'output': filename})
                return sf.read(filename, dtype='float32')[0]
            except Exception as exc:
                self.unload()
                self.state, self.error = 'error', str(exc)
                raise
            finally:
                Path(filename).unlink(missing_ok=True)

    def unload(self):
        with self.lock:
            if self.process:
                if self.process.poll() is None:
                    self.process.terminate()
                    try:
                        self.process.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        self.process.kill()
                        self.process.wait(timeout=10)
                self.process.stdin.close()
                self.process.stdout.close()
                self.process = None
            if self._log:
                self._log.close()
                self._log = None
            self.state, self.device = 'unloaded', None
