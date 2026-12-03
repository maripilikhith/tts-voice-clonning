# Voice Studio validation

Verified on this Windows machine on **2 December 2026**. The application is available at **http://127.0.0.1:8765** while `start.bat` is running. Setup and all selected model downloads completed; see `data/setup-status.json` and `data/setup-telugu-status.json`.

## Completed checks

| Check | Observed result |
| --- | --- |
| NVIDIA device | RTX 5060 Laptop GPU, 8,151 MiB VRAM; driver 610.74 |
| CUDA compatibility | PyTorch 2.8.0+cu128, CUDA runtime 12.8, compute capability 12.0; native `sm_120` included |
| Actual GPU operations | Matrix multiplication and convolution passed |
| Real model loading | English Chatterbox 0.1.2 loaded from the local weights; Perth watermark initialized |
| Direct real inference | Generated 6.70 seconds of audio at 24 kHz; peak allocated GPU memory approximately 3.25 GiB |
| End-to-end API generation | Uploaded licensed reference, trimmed it, saved/renamed a profile, generated 3 chunks over 2 paragraphs, and assembled 9.15 seconds of narration |
| Measured API job time | 33.51 seconds from job creation to completion, including model loading; not a general throughput guarantee |
| Reference input formats | WAV, MP3, M4A/AAC, FLAC, OGG/Vorbis and WebM/Opus successfully decoded/uploaded |
| Browser recording containers | A streaming WebM file without container duration successfully uploaded and acquired its duration from decoded samples |
| Outputs | Native 24 kHz PCM 24-bit WAV, 320 kbps MP3, and explicitly estimated SRT exported successfully |
| Watermark retention | Perth reported mean detection scores of 1.0 for the tested final WAV and decoded MP3; this is a test result, not a guarantee for every transformation |
| Cancellation and retry | Cancelled after completing two chunks; resumed without changing their SHA-256 hashes |
| Paragraph regeneration | Regenerated one paragraph; unrelated chunks retained identical SHA-256 hashes |
| Persistence | Saved profile and completed history survived an actual backend process shutdown and restart |
| Generation deletion | Removed test generation audio, cache and reference snapshot; retained the separate main smoke-test narration |
| Backend tests | **17 passed**, covering chunking, long text, uploads, file/origin guards, profile lifecycle, recovery, assembly, export parameters, Telugu Unicode, saved language/model routing, and engine switching |
| Frontend tests | **9 passed**, covering draft/undo/redo/navigation, saved voice selection, error handling, reference upload/save/consent, recorder lifecycle, Telugu generation requests and English availability when Telugu is not installed |
| Frontend build | TypeScript and Vite production build passed |
| Browser UI | Reference/output waveforms loaded, generated audio played, playback speed changed, history opened, and dark/light themes rendered |
| Responsive layout | Desktop and 390 px mobile layout inspected; horizontal overflow caused by hidden upload inputs corrected |
| Windows launchers | Start and graceful stop tested. Server runs as a hidden local Windows process |
| Independent background setup | Launched separately, survived the initiating Codex command ending, performed environment/model checks and the frontend build, and recorded `complete` |

## Evidence files

- `data/environment.json`: hardware and actual CUDA-kernel checks.
- `models/chatterbox/manifest.json`: selected weight repository and exact revision.
- `data/smoke.json`, `data/smoke.wav`: direct model inference and memory/timing report.
- `data/smoke-api/report.json`: actual application generation/export report.
- `data/smoke-api/narration.wav`, `.mp3`, `.srt`: generated speech and exports.
- `data/smoke-api/workflow-report.json`: cancellation, cache, regeneration and restart results.
- `data/smoke-api/formats-report.json`: format checks and watermark measurements.
- `data/smoke-api/similarity-report.json`: reference/output speaker embedding comparison, cosine similarity **0.9257**. This uses Chatterbox’s own encoder family and has no calibrated pass threshold; it is not an independent listening evaluation.
- `data/setup.log`, `data/setup-status.json`: independent background setup completion.

The test reference is **LibriSpeech 1688-142285-0007**, licensed CC BY 4.0 and attributed in `THIRD_PARTY_NOTICES.md`. The saved profile is explicitly named **LibriSpeech test voice · CC BY 4.0**. These are actual model outputs, not prerecorded or placeholder narration.

## Remaining personal acceptance checks

1. **Your voice and accent:** For a personal quality check, record or upload 6–15 seconds, save your profile, generate a short paragraph, and compare by listening. Personal speaker likeness and Indian English accent preservation have not been verified.
2. **Physical microphone:** Recorder start/pause/resume/stop/error handling passed automated tests using media API doubles, and real browser-style WebM decoding passed. Capturing speech from your physical microphone and checking its noise level still requires your participation and browser permission.
3. **Full-hour stress run:** Long-text splitting was tested with 650 sentences, and real generation exercised multiple paragraphs and recovery. An uninterrupted full 60-minute narration has not been rendered on this machine. The streaming assembly and sequential inference paths are designed for that length, but total wall time depends on the script and hardware load.

The native model, code and settings are functional. English and Telugu are enabled with separate local models. Fine-tuning is not included or required. CPU fallback is implemented but has not been benchmarked here. Inference defaults to FP32 for the upstream decoder’s dtype compatibility; unsupported half-precision conversion is not forced.

## Telugu verification (2 December 2026)

- Downloaded all selected Telugu weights and the isolated Chatterbox 0.1.6 runtime. Verified the runtime SHA-256 and all three checkpoint SHA-256 hashes; manifest and background status report completion.
- The tokenizer has **2,521 tokens**, including `[te]` at token ID **2,520**. Native Telugu text reaches the Telugu model; the English checkpoint and package remain unchanged.
- Actual CUDA inference with a licensed Telugu FLEURS reference produced **5.46 seconds** of speech at **24 kHz** from two Telugu paragraphs. The first cold job, including initial imports/model load, took **145.11 seconds**; this is an observed cold-start measurement, not a throughput guarantee.
- WAV, 320 kbps MP3 and UTF-8 Telugu SRT exports passed. The initial exported WAV's Perth mean detection score was **1.0**.
- A real English generation then completed with the original `chatterbox-english-0.1.2` model. Health confirmed the Telugu model had been unloaded.
- Regenerating the second Telugu paragraph switched back to Telugu and completed successfully. The first paragraph's chunk retained an identical SHA-256 hash, and the English model was unloaded.
- Browser verification confirmed English/Telugu selection, unchanged speed/expressiveness controls, Telugu input rendering with intact vowel signs, and a clear setup message while the model was not yet installed. After installation, Telugu generation was enabled, the model showed loaded, and the generated Telugu waveform played to its 5-second endpoint. The pre-existing script draft and English selection were restored.

Evidence: `data/smoke-telugu/report.json`, `data/smoke-telugu/telugu.wav`, `data/smoke-telugu/telugu.mp3`, `data/smoke-telugu/telugu.srt`, `data/smoke-telugu/watermark.json`, and `models/chatterbox-telugu/manifest.json`. The test profile is **Telugu test voice · FLEURS CC BY 4.0**, with attribution in `THIRD_PARTY_NOTICES.md`. The exported sample is the first take; paragraph regeneration creates a later take in Generation History.

These checks verify actual model inference, language routing, exports and recovery. Telugu pronunciation, naturalness and similarity to the user's voice still require listening; no human quality score or independent ASR score is claimed.

## Appearance update (3 December 2026)

- Theme selection is applied before the first React render and before painting subsequent changes. Page colors, native control color scheme and browser theme color use the selected appearance. Light mode opts out of automatic browser darkening.
- The sidebar scrolls in short/zoomed windows, and its decorative privacy card is hidden below 800 px viewport height so controls remain reachable.
- Frontend tests: **11 passed**, including repeated light/dark toggles, both saved preferences after remount, and toggling when localStorage access throws. Backend tests: **17 passed** using disposable test data.
- Direct Chrome interaction could not be verified during this update: desktop automation could not reliably identify the current browser URL and stopped. The tests above are automated DOM tests, not a claim of live Chrome visual verification.
