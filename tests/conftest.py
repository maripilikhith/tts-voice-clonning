"""Every test invocation, including one-file runs, uses disposable local data."""
import os
import tempfile

_test_data = tempfile.TemporaryDirectory(prefix='voice-studio-tests-')
os.environ['VOICE_STUDIO_DATA'] = _test_data.name
