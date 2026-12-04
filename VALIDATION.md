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

## Voice to Voice and Telugu reliability (3 December 2026)

- **24 backend and 17 frontend tests passed.** Coverage includes real FFmpeg decoding of MP3 and MP4 uploads, silence rejection, bounded segments, exact timeline assembly, pitch-preserving duration fitting, queue cancellation/resume, cached-segment reuse, WAV/MP3 exports, profile selection, conversion history routing, upload errors and Telugu language selection.
- Real Chatterbox voice conversion processed a licensed Telugu FLEURS excerpt with added silence, using the licensed LibriSpeech test profile as the target voice. The resulting WAV is **12.0220417 seconds**, exactly the decoded source length (**288,529 frames at 24 kHz**). Two speech segments completed in **40.41 seconds** including model loading. Detected silence intervals remained zero-valued; WAV and MP3 exports passed. These are measured timings for one run, not a speed guarantee.
- The new sidebar entry, source-upload screen, saved voice selector, completed result and playback control were inspected in the in-app browser. The result waveform loaded and playback started. Browser file-chooser automation lost its tab session during upload, so upload coverage comes from component and real local API checks rather than a completed browser-picker test.
- A real short Telugu narration exposed unused acoustic token ID **7251** reaching a decoder whose vocabulary ends at **6560**. The private Telugu loader now truncates at EOS and filters invalid acoustic IDs before decoding. Its regression test covers unsupported IDs, retained valid speech tokens, EOS termination and empty-output feedback.
- After restarting with the decoder fix, the exact failed Telugu job resumed to completion (**3.89 seconds** of output). Its previously completed first chunk retained the same SHA-256 hash. A subsequent English job produced **3.36 seconds**; health confirmed the Telugu and conversion models were unloaded. This session used **CPU fallback**: the current Torch runtime reported no visible CUDA devices, even though the earlier saved hardware report describes the RTX GPU.
- Telugu script input/import now selects Telugu automatically, and saved Telugu drafts reopen in Telugu mode. A manual conflicting English selection shows an inline **Use Telugu** action and blocks the invalid request before it reaches the server.
- Final TypeScript checking and Vite production build passed; the local backend serves the updated frontend.

Evidence is private and excluded from Git: `data/smoke-conversion/report.json`, `guide.mp3`, `converted.wav`, `converted.mp3`, and `tts-switching.json` (model-switch/recovery check). This verifies real inference and timing behavior; it does not establish a human pronunciation, acting-delivery, or personal speaker-similarity score. Video input produces audio output, and no source-separation or automatic transcript is included.

## Tenglish mixed-language section (3 December 2026)

- **26 backend and 24 frontend tests passed (50 total).** New coverage includes enforced Telugu routing for the Tenglish mode, unchanged mixed text and paragraph boundaries, missing-model feedback before job creation, separate draft/settings persistence, preset parameters, alternate-take seeds, resume/polling, error feedback and history routing. Existing English, Telugu and conversion tests passed.
- TypeScript checking and Vite production build passed. The local backend was restarted while idle to load the new request mode and serves the current compiled frontend.
- A real mixed Telugu/English passage using the licensed FLEURS test voice produced **6.63 seconds at 24 kHz**, across **three chunks**. The run took **74.49 seconds** on CPU, including model loading. The stored original text, both scripts in chunk text, WAV, MP3 and UTF-8 SRT exports passed verification.
- In-app browser inspection confirmed the new sidebar section, readable mixed-script editor, voice selection, Calm/Conversational parameter changes, Generate enablement after text entry, completed waveform and playback start. The example draft was cleared and Conversational restored afterward. The browser session expired before a final playback-end observation; no Chrome-specific or human listening score is claimed.

Reproduce inference with `scripts/smoke_tenglish.py --profile-id <permitted-saved-voice-id>`. Private evidence: `data/smoke-tenglish/report.json`, `tenglish.wav`, `tenglish.mp3`, `tenglish.srt`, and the persisted job. These checks confirm functioning mixed-language synthesis and exports, not "most human" quality or similarity to the user's own voice.


## Hinglish mixed-language section (3 December 2026)

- **31 backend and 31 frontend tests passed (62 total).** Coverage includes enforced Hindi routing, the actual `hi` model call, unchanged mixed text and Devanagari punctuation, voice snapshots, missing-model rejection, isolated Tenglish/Hinglish drafts, delivery presets, alternate seeds, resume/polling, API failures and history routing. Existing English, Telugu, conversion and theme tests passed. The older unsupported-language fixture now uses an unsupported code because Hindi is accepted.
- TypeScript checking and Vite production build passed. The idle backend was restarted, and the served HTML and both compiled assets were byte-compared with `frontend/dist`. Health reports Hindi installed and ready, with English and Telugu unloaded during Hindi inference.
- A real mixed Hindi/English passage using the licensed LibriSpeech test voice produced **6.35 seconds at 24 kHz** across **three chunks**, in **299.47 seconds on CPU**, including model loading. Original text, chunk content, finite non-silent WAV, MP3 and UTF-8 estimated SRT exports passed verification. No additional model download was required.
- Browser inspection confirmed the Hinglish sidebar section, readable Devanagari/English example, Calm preset adjustments, separate Tenglish draft and completed result. Playback changed to Pause and then returned to Play at **0:06 / 0:06**. The temporary example was cleared and the Conversational preset restored after checking.

Reproduce with `.venv\Scripts\python.exe scripts\smoke_hinglish.py --profile-id <permitted-saved-voice-id>`. Private evidence is excluded from Git under `data/smoke-hinglish/` (`report.json`, `hinglish.wav`, `hinglish.mp3`, `hinglish.srt`) and the saved job. This verifies synthesis, exports and playback with a licensed test voice; it is not a human pronunciation/naturalness assessment or a similarity test against the user's personal voice. A Hindi/English voice reference is recommended for user listening trials.


## Buzz reduction and smooth output (4 December 2026)

- **74 distinct tests validated: 41 backend and 33 frontend.** The backend full run passed 40 tests, followed by 16 targeted conversion/quality tests including the added room-noise pause regression (41 distinct backend tests). The final frontend run passed all 33. TypeScript and the final Vite build passed. Coverage includes known-noise reduction, bounded speech attenuation, zero-lag alignment, silence, finite samples, conditioning-copy preservation, gain limits, peak limiting, exact conversion frame counts, model-free cleanup, immutable original audio/chunks, comparison/MP3 exports, failure feedback and existing workflows.
- Diagnosis on local audio found a quiet reference at **−41.68 dB RMS**, with some earlier narration receiving over 20 dB of final gain. These observations support addressing both reference conditioning and unrestricted gain; they do not prove that all perceived buzz has a single cause.
- A controlled test added known 50/150 Hz buzz and broadband noise to licensed FLEURS speech. Balanced/Strong reduced the noise-only interval by **10.38/14.04 dB**, with speech projection gain **0.994/0.993**. Whole-recording SNR improved from **21.79 dB** to **23.69/23.89 dB**. These are signal measurements on that fixture, not a subjective quality score.
- Five real saved takes (Telugu, Voice to Voice, Hinglish, Tenglish, English) were cleaned through the running API. Original WAV and chunk hashes stayed unchanged; WAV, MP3 and comparison exports passed. At matched speech level, low-energy-frame reduction was **5.41, 3.60, 5.48, 6.76 and 8.75 dB**, respectively. This is a background-noise proxy; quiet speech can also contribute to those frames. Conversion duration was exactly preserved. The Telugu take at 1.1× speed changed by **3.79 ms** because of tempo matching; the other four retained their sample counts.
- A fresh real Telugu generation with the previously quiet saved voice passed cleaned reference conditioning and WAV/MP3/SRT export. The unchanged original was **−41.68 dB RMS**, the separate conditioning copy **−23.93 dB RMS**, and the **3.38-second** output **−18.95 dB RMS**. It took **182.52 seconds on CPU**.
- A fresh real Voice to Voice run using licensed Telugu source speech and the saved target voice passed with cleanup enabled: **12.0220417 seconds** for both source and output, **two segments**, detected gaps preserved exactly, WAV/MP3 exports passed, **137.80 seconds on CPU**.
- Browser checks confirmed default Balanced selection, successful Strong cleanup through the UI, queue/completion state, refreshed result links, the previous-WAV comparison and completed playback at **0:06 / 0:06**. The comparison audio element reported `ended=true`, `paused=true` and no media error. No subjective listening/naturalness or personal voice-similarity score is claimed.

Private evidence stays under `data/audio-quality/`: `before-analysis.json`, `controlled-noise.json`, `cleanup-report.json`, `generation-report.json`, and `conversion/report.json`, plus the saved jobs and comparison WAVs. Reproduce saved-take cleanup with `scripts/smoke_cleanup.py --job-id <id>`; fresh synthesis with `scripts/smoke_voice_quality.py --profile-id <permitted-id>`; conversion with `scripts/smoke_conversion.py <permitted-source> --profile-id <permitted-id> --output data/audio-quality/conversion`. Cleanup can soften subtle vocal details at Strong and does not repair every vocoder artifact or guarantee human delivery. Original recordings and prior results remain available.
