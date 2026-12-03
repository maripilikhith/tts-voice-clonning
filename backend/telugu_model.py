"""Local loader for the Telugu adaptation of Chatterbox Multilingual.

The pinned 0.1.6 wheel is imported in a separate package namespace. English
continues to use the installed 0.1.2 package and its original checkpoint.
Hindi uses the adaptation's retained multilingual vocabulary with the hi tag.
No remote code or model-hub lookup is executed by this loader.
"""
import importlib
import importlib.util
import json
import sys

from .config import TELUGU_MODELS, TELUGU_RUNTIME


def clean_speech_tokens(tokens, vocab_size=6561):
    """Keep acoustic IDs only; the T3 output head also contains unused IDs.

    The pinned runtime only removes BOS/EOS, allowing e.g. ID 7251 to reach
    S3Gen's 6561-entry embedding and crash. Keep EOS truncation before filtering.
    """
    if tokens.ndim != 1 and not (tokens.ndim == 2 and tokens.shape[0] == 1):
        raise ValueError('Expected a single speech-token sequence.')
    tokens = tokens.flatten()
    end = (tokens == vocab_size+1).nonzero().flatten()
    if end.numel():
        tokens = tokens[:int(end[0])]
    tokens = tokens[(tokens >= 0) & (tokens < vocab_size)]
    if not tokens.numel():
        raise RuntimeError('The model produced no usable speech. Try a longer sentence or a different seed.')
    return tokens


def load_telugu_model(device):
    import torch
    from safetensors.torch import load_file
    from tokenizers import Tokenizer

    namespace = 'voice_studio_multilingual'
    if namespace not in sys.modules:
        package = TELUGU_RUNTIME / 'chatterbox'
        spec = importlib.util.spec_from_file_location(namespace, package / '__init__.py', submodule_search_locations=[str(package)])
        module = importlib.util.module_from_spec(spec)
        sys.modules[namespace] = module
        try:
            spec.loader.exec_module(module)
        except Exception:
            for name in list(sys.modules):
                if name == namespace or name.startswith(namespace + '.'):
                    del sys.modules[name]
            raise
    mtl = importlib.import_module(namespace + '.mtl_tts')
    # Private multilingual namespace shared by Telugu and Hindi; installed packages stay unchanged.
    mtl.drop_invalid_tokens = clean_speech_tokens
    configuration = json.loads((TELUGU_MODELS / 'config.json').read_text(encoding='utf-8'))
    if configuration.get('language') != 'te' or configuration.get('vocab_size') != 2521:
        raise RuntimeError('Unexpected Telugu model configuration. Rerun setup-telugu.bat.')

    class TeluguConfig(mtl.T3Config):
        @property
        def is_multilingual(self):
            # Upstream checks vocab == 2454; this adaptation extends it to 2521.
            return True

    class TeluguTokenizer(mtl.MTLTokenizer):
        def __init__(self, path):
            # Telugu and Hindi need no Chinese dictionary or Japanese packages.
            # Keep the upstream language-tag + space encoding without hub calls.
            self.tokenizer = Tokenizer.from_file(str(path))
            self.check_vocabset_sot_eot()
            vocab = self.tokenizer.get_vocab()
            if not {'[te]', '[hi]', '[en]'}.issubset(vocab) or self.tokenizer.get_vocab_size() != 2521:
                raise RuntimeError('The multilingual tokenizer does not match the checkpoint. Rerun setup-telugu.bat.')

    ve = mtl.VoiceEncoder()
    ve.load_state_dict(torch.load(TELUGU_MODELS / 've.pt', map_location='cpu', weights_only=True))
    ve.to(device).eval()
    t3 = mtl.T3(TeluguConfig(text_tokens_dict_size=2521))
    t3.load_state_dict(load_file(str(TELUGU_MODELS / 't3_mtl_te.safetensors'), device='cpu'))
    t3.to(device).eval()
    s3gen = mtl.S3Gen()
    s3gen.load_state_dict(torch.load(TELUGU_MODELS / 's3gen.pt', map_location='cpu', weights_only=True))
    s3gen.to(device).eval()
    tokenizer = TeluguTokenizer(TELUGU_MODELS / 'grapheme_mtl_merged_expanded_v1.json')
    mtl.SUPPORTED_LANGUAGES['te'] = 'Telugu'
    return mtl.ChatterboxMultilingualTTS(t3, s3gen, ve, tokenizer, device)
