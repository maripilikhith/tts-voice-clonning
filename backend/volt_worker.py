"""Private subprocess: isolate modern Transformers from Chatterbox's pinned version."""
import json
import os
from pathlib import Path
import sys
import traceback

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '.runtime' / 'volt'))
os.environ['HF_HUB_OFFLINE'] = '1'
os.environ['TRANSFORMERS_OFFLINE'] = '1'
os.environ['HF_HUB_DISABLE_TELEMETRY'] = '1'
os.environ['TOKENIZERS_PARALLELISM'] = 'false'


def main():
    # Third-party progress output must never become a protocol response.
    protocol = sys.stdout
    sys.stdout = sys.stderr
    import numpy as np
    import soundfile as sf
    import torch
    from qwen_tts import Qwen3TTSModel
    torch.set_num_threads(min(4, torch.get_num_threads()))
    model = None
    prompt_key = prompt = None
    for line in sys.stdin:
        try:
            request = json.loads(line)
            if request['action'] == 'load':
                if not torch.cuda.is_available() or os.environ.get('VOICE_STUDIO_DEVICE') == 'cpu':
                    raise RuntimeError('Volt needs an available CUDA GPU. Select Classic for CPU generation.')
                if model is None:
                    model = Qwen3TTSModel.from_pretrained(str(ROOT / 'models' / 'volt'),
                        device_map='cuda:0', dtype=torch.bfloat16, attn_implementation='sdpa',
                        local_files_only=True)
                result = {'sample_rate': 24000, 'device': 'cuda'}
            elif request['action'] == 'generate':
                if model is None:
                    raise RuntimeError('Load the voice engine first.')
                torch.manual_seed(request['seed'])
                torch.cuda.manual_seed_all(request['seed'])
                np.random.seed(request['seed'])
                key = (request['reference'], request.get('reference_text', '').strip())
                with torch.inference_mode():
                    if prompt_key != key:
                        samples, rate = sf.read(key[0], dtype='float32')
                        prompt = model.create_voice_clone_prompt(ref_audio=(samples, rate),
                            ref_text=key[1] or None, x_vector_only_mode=not bool(key[1]))
                        prompt_key = key
                    wavs, rate = model.generate_voice_clone(text=request['text'],
                        language={'en': 'english', 'te': 'telugu', 'hi': 'hindi'}[request['language']],
                        voice_clone_prompt=prompt, temperature=request.get('temperature', .8),
                        max_new_tokens=1000)
                samples = np.asarray(wavs[0], dtype=np.float32).reshape(-1)
                if rate != 24000 or len(samples) < 2400 or not np.isfinite(samples).all():
                    raise RuntimeError('Volt returned invalid audio. Retry this chunk with another seed.')
                if len(samples) >= 78 * rate:
                    raise RuntimeError('The model exceeded the speech limit. Shorten this sentence and retry.')
                sf.write(request['output'], samples, rate, subtype='FLOAT')
                result = {'sample_rate': rate, 'frames': len(samples),
                          'peak_gpu_mb': round(torch.cuda.max_memory_allocated() / 2**20)}
            else:
                raise ValueError('Unknown worker request.')
            protocol.write(json.dumps({'ok': True, **result}) + '\n')
        except Exception as exc:
            traceback.print_exc(file=sys.stderr)
            protocol.write(json.dumps({'ok': False, 'error': str(exc)}) + '\n')
        protocol.flush()


if __name__ == '__main__':
    main()
