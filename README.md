# Voice Studio

A private Windows voice cloning studio for turning scripts into narration with your own voice. React + TypeScript + Vite + Tailwind, FastAPI, SQLite, FFmpeg, WaveSurfer, and a real local Chatterbox model. No account or paid API.

## Quick start on your installed laptop

For complete beginner-friendly instructions, open [HOW TO RUN VOICE STUDIO.txt](HOW%20TO%20RUN%20VOICE%20STUDIO.txt). It includes VS Code steps, copy-paste commands, model setup, troubleshooting, and CPU/GPU selection.

In VS Code, open **Terminal > New Terminal**, choose **PowerShell**, and run:

```powershell
Set-Location -LiteralPath 'D:\voice cloning agent'
.\start.bat
```

This path is the existing installation on this laptop. If you cloned the project elsewhere, use your actual project folder instead. Wait for the ready message, then open [Voice Studio](http://127.0.0.1:8765). The browser normally opens automatically. No separate frontend terminal, environment activation, or running Codex session is required.

To stop the background server:

```powershell
Set-Location -LiteralPath 'D:\voice cloning agent'
.\stop.bat
```

Closing the browser does not stop the server. Run `start.bat` again after restarting Windows. You can also double-click `start.bat` and `stop.bat` in File Explorer. Existing installations do not need setup on every launch; for a new checkout, follow **Start** below.

## Production workflow

Voice Studio, Tenglish, and Hinglish now offer **Preview first chunk**, a **Pronunciation dictionary**, and an optional **Volt** engine. Preview renders only the first chunk and keeps the full script for the final take. Preview entries are labeled in history.

- **Classic** retains the existing Chatterbox models, expression/CFG controls, CPU support, and Perth watermark. Existing saved jobs resume with their original engine.
- **Volt** uses a pinned [Volt-TTS](https://huggingface.co/openarcane/Volt-TTS) model for English, Telugu, Hindi, and mixed scripts. Run `./setup-volt.bat` once, then choose **Volt · multilingual** under **Voice engine**. It requires a CUDA GPU; the publisher specifies approximately 8 GB VRAM. The isolated runtime leaves Classic's dependencies unchanged. Downloads are resumable and checksummed; allow about 7 GB additional disk space, plus temporary download space. This is an upstream preview model: audition pronunciation and voice similarity rather than assuming every take will improve.
- For Volt, **Reference transcript & delivery variation** accepts the exact words in your saved, trimmed voice recording. An accurate transcript enables speech-and-text conditioning; leave it blank to use speaker-embedding conditioning. Changing the selected reference clears the transcript. Expression and CFG belong to Classic; Volt has its own delivery variation control.
- Pronunciation rules are literal, case-sensitive, whole-word substitutions, including Telugu and Hindi characters. Longer phrases win and replacements do not cascade. The original script stays saved; the synthesized chunks and estimated subtitles use the spoken spelling. Empty rules must be completed or removed.
- **Export quality** shows measured LUFS, true peak, and WAV format for new renders. Existing takes can be analyzed with **Measure audio levels**. These are delivery measurements, not a naturalness or pronunciation score. Leveling retains the conservative gain cap and peak headroom from the audio cleanup workflow.

Only one inference engine occupies the GPU at a time. Switching to Classic or voice conversion shuts down Volt's separate worker; app shutdown releases it as well. Worker failures and timeouts retain completed chunks for resume. Model and package versions are recorded in `models/volt/manifest.json`; troubleshooting output stays in `data/volt-worker.log`.

The implementation rationale and primary sources are in [MODEL_DECISIONS.md](MODEL_DECISIONS.md). Local technical benchmark results are saved under `data/research/` and are deliberately excluded from Git along with your voice recordings.

## Start

For a fresh checkout, install Git and the prerequisites below, then run:

```powershell
git clone https://github.com/maripilikhith/tts-voice-clonning.git
cd tts-voice-clonning
code .
```

In the VS Code PowerShell terminal, run `./setup.bat` once, then `./start.bat` whenever you want to use the app. Existing installations can keep using their current project folder. The repository contains the application, tests and setup scripts; model weights, environments, voice recordings and generated audio stay local and are not included in Git.

1. Run **setup.bat** once. It creates a project-local Python 3.11 environment, checks your GPU, installs CUDA 12.8 PyTorch, downloads the English model, checks the engine, and builds the frontend. The first setup requires internet and several GB of downloads. Allow approximately 18 GB of working space including caches.
2. Run **start.bat**. Open **http://127.0.0.1:8765** if your browser does not open automatically. The built React frontend and API are served by one local Python process to save memory.
3. Record or upload a clean 6–15 second voice sample. Preview it, adjust the highlighted trim region, confirm permission, and save a voice profile.
4. Paste a script and select **Generate voice**. The first generation loads the model; subsequent generations reuse it. Listen before publishing, then download WAV or MP3.
5. Run **stop.bat** to cancel queued work and shut down after the current chunk. A forced interruption can be resumed from Generation History.

Only the setup process uses the internet for software and weights. Inference loads explicit local files; start.bat also sets offline flags for Hugging Face and Transformers. Voice audio is never uploaded to a cloud service.

For downloads that must continue after closing Codex, run **setup-background.bat**. It launches an independent hidden Windows process, retries failed setup up to 20 times, and records progress in `data/setup.log` and `data/setup-status.json`. Keep the computer awake and online; a usage limit in Codex does not control that process. Already downloaded model files are reused.

## Cleaner audio and smoother output

**Noise reduction** defaults to **Balanced** in Voice Studio, Tenglish, Hinglish and Voice to Voice. It gently reduces steady buzz/hiss and low rumble, smooths chunk edges, and keeps the original voice recording untouched. **Strong** reduces more noise but can soften breaths and consonants; **Off** bypasses denoising. Natural expression, pronunciation and voice similarity still depend on the model and your reference.

New generations condition from a cleaned, gently leveled copy of the saved voice. Voice to Voice also cleans source segments and distinguishes steady room noise from spoken pauses. It retains the exact source length. Final volume uses a single measured gain across the take, with a maximum 12 dB boost and peak protection, to avoid dramatically amplifying a very quiet noisy recording. The −16 LUFS setting is a target, not a promise to force every quiet recording to that level.

For an **existing result**, open it from Generation History and select **Clean up audio** under the player. Choose Balanced first, or Strong for persistent noise. This creates a separate **Cleaned take** from the saved speech chunks without loading or running the voice model. Your previous take, reference and raw chunks remain unchanged. Expand **Compare before cleanup** to listen to or download the preceding WAV; the cleaned result has its own WAV/MP3 downloads. Cleanup works across all language sections and conversions. Repeating cleanup always uses the saved raw speech chunks instead of repeatedly filtering the last cleaned result.

Use a clear recording at a healthy microphone level, 6–15 seconds with no music or overlapping speakers. Cleanup cannot reconstruct badly clipped or distorted speech, remove every model artifact, or guarantee human-level delivery. Classic's built-in watermarking remains enabled during generation.

## Voice to Voice: follow a reference performance

Open **Voice to Voice** in the sidebar to use an existing narration as the guide:

1. Upload an MP3, WAV, M4A, FLAC or OGG recording, or an MP4, MOV, MKV or WebM video. Video input uses its audio track. Maximum: 100 MB and 10 minutes.
2. Select your saved **Output voice**. Create a profile under **My Voices** first if needed.
3. Choose **Convert to my voice**. The recording supplies the words and delivery; your profile supplies the target voice. English and Telugu speech can be supplied directly, without a transcript or translation.
4. Compare the result with the original, then download WAV or MP3. The result is audio, not a re-encoded video. Conversions also appear in **Generation History** and open in their own section.

Conversion uses the locally installed Chatterbox voice-conversion engine and acoustic weights already downloaded by `setup.bat`; no additional model download or paid API is needed. Only one inference engine occupies GPU memory at a time. Text narration, conversion, cancellation and resume share the same sequential worker.

The source is split into bounded speech segments. Detected silent gaps remain on the original timeline, and each converted segment is fitted to its original duration using pitch-preserving processing. The final WAV matches the decoded source length. Pronunciation, emotion and speaker similarity are model-dependent and are not guaranteed to be identical. Clean, single-speaker narration works best; music and overlapping speakers are not separated. Built-in Perth watermarking remains enabled. No transcript or SRT is created for conversion.

Original media, decoded source, target-voice snapshot and completed segments are stored privately under `data/jobs/<id>/`. Cancellation finishes the current segment; **Resume saved conversion** reuses completed segments. Deleting a conversion removes its associated source and output files.

## Tenglish: Telugu + English in one script

Use the separate **Tenglish** sidebar section for mixed-language narration:

1. Choose your saved voice. A clean 6–15 second reference of you speaking both Telugu and English is a useful starting point for mixed-language delivery.
2. Type, paste, or import UTF-8 TXT with Telugu in తెలుగు script and English words in English. For example: `నేను office కి వెళ్తున్నాను, evening meeting ఉంది.` This is not automatic translation or Romanized-Telugu transliteration.
3. Start with **Conversational** delivery. **Calm** lowers pace/expression and lengthens pauses; **Expressive** increases expression. You can adjust pace, expression, sentence/paragraph pauses, guidance and loudness. These are parameter presets, not guarantees of human-level quality.
4. Select **Generate Tenglish audio**. Preview the result and download WAV, MP3 (128–320 kbps) or estimated SRT.
5. Use **Try another take** to generate the current text and voice with a different seed, or expand **Saved text & individual paragraphs** to regenerate only a paragraph. Cancellation and resume reuse completed chunks.

The section always uses the installed Telugu model, including English words in the same text. It has its own browser-saved draft and settings, separate from Voice Studio. Jobs are labeled **Tenglish** in Generation History and reopen in this section with their saved text and settings. Existing English, Telugu and Voice to Voice workflows remain available.

Naturalness, English pronunciation and speaker similarity depend on the voice reference, text and model. Use punctuation to guide phrasing and blank lines for paragraph pauses. Spell abbreviations as you want them read, or use a phonetic Telugu spelling for a troublesome name. Listen and compare takes; no automatic naturalness score or guaranteed "most human" result is claimed.

## Hinglish: Hindi + English in one script

Open **Hinglish** in the sidebar, choose your saved voice, and paste Hindi in **देवनागरी** with English words in English. For example: `आज हमारी team meeting है। Please join on time.` Select **Generate Hinglish audio**, preview it, and download WAV, MP3 or estimated SRT.

Hinglish has its own browser-saved draft and settings. Conversational, Calm and Expressive use the same delivery controls as Tenglish: pace, expression, sentence/paragraph pauses, voice guidance, seed and loudness. **Try another take**, paragraph regeneration, cancel/resume and Generation History work in this section too. A clean 6–15 second recording of your voice speaking Hindi and English helps cross-language pronunciation; the app does not automatically translate or transliterate Romanized Hindi. Listen to the output before sharing.

This uses the retained Hindi capability of the installed Chatterbox multilingual Telugu adaptation, with the **hi** language tag. If Telugu/Tenglish already works, there is **no additional model download**. On a fresh installation, run **setup-telugu.bat** (or **setup-telugu-background.bat** to continue downloading independently of Codex) to install the shared multilingual files. The filename reflects the original setup; it now supplies both Telugu and Hindi. English keeps its original checkpoint. Hindi is also available in the regular Language selector; pasting Devanagari selects it automatically.

## Telugu input and output

English remains available with its original model and settings. Telugu uses a separate, locally stored Telugu-trained Chatterbox model.

1. On an installation that does not yet have Telugu, run **setup-telugu.bat** once (approximately 3.2 GB). For a download independent of Codex or your terminal, use **setup-telugu-background.bat**. Keep Windows awake and online. Progress is in `data/telugu-download.log`, errors in `data/telugu-download-error.log`, and background status in `data/setup-telugu-status.json`. Completed files are reused and incomplete HTTP downloads resume.
2. Start the app with **start.bat**, then select **Telugu · తెలుగు** under **Language**. Typing, pasting or importing Telugu script also selects Telugu automatically, including when reopening a saved Telugu draft. If English is manually selected for Telugu text, a nearby **Use Telugu** action explains the mismatch before submission.
3. Record or upload 6–15 seconds of clear Telugu speech and save a voice profile. Existing profiles can also be selected, but a same-language reference generally gives better pronunciation.
4. Type, paste, or import a UTF-8 TXT script in Telugu, such as `నమస్కారం, మీరు ఎలా ఉన్నారు? మన తెలుగు భాష చాలా అందమైనది.` Select **Generate voice** and download WAV/MP3 as usual.
5. Select **English** to use the existing English workflow. Only one model is kept in memory; the first generation after switching languages reloads the selected model.

This is text-to-speech, not translation: English text is not automatically translated into Telugu. The Telugu adaptation also accepts Telugu mixed with English words, with variable pronunciation. Speed, expressiveness, CFG, pauses, seed, normalization, saved chunks, resume, paragraph regeneration and SRT exports work with both language settings. Telugu vowel signs and conjuncts are preserved when splitting long scripts. English mode rejects Telugu script with a prompt to select Telugu, instead of producing unusable audio.

Telugu model: [Shankar Pandala's Chatterbox Telugu adaptation](https://huggingface.co/shankarpandala/chatterbox-telugu), CC BY 4.0, with MIT base acoustic components. The model card and pinned revision are retained in `models/chatterbox-telugu`. See `THIRD_PARTY_NOTICES.md` for attribution. The original English installation is unchanged; Telugu's pinned Chatterbox 0.1.6 code is loaded under a separate Python namespace from `.runtime/chatterbox-multilingual-0.1.6`.

## Requirements and compatibility

- Windows 11, Node.js 22 or newer, Python available on PATH, FFmpeg **and ffprobe** on PATH.
- Python 3.11.11 is installed separately inside `.runtime/python`; your existing Python installation is retained.
- NVIDIA RTX 5060: selected build is **PyTorch 2.8.0 + CUDA 12.8**, matching Torchaudio 2.8.0. A separate CUDA toolkit is not required. Setup never installs drivers.
- CUDA compatibility is checked with real matrix multiplication and convolution, not just `nvidia-smi`. See `data/environment.json` for the machine report.
- Chatterbox 0.1.2 normally pins Torch 2.6. Its package is intentionally installed with `--no-deps` after explicit compatible dependencies, preventing a downgrade that would break Blackwell support. The selected combination passed an actual CUDA inference smoke test. Upstream package metadata still reports the deliberate Torch override if `pip check` is used. `requirements.lock.txt` constrains the tested transitive dependencies; Torch and Chatterbox are pinned separately in setup.
- FP32 is used for the upstream mixed-dtype decoder. Blindly enabling half precision is avoided. One model, sequential chunks, lazy loading, inference mode, and bounded audio assembly keep memory predictable. Settings → Release memory unloads the model.
- If CUDA is unavailable, the engine uses CPU. To explicitly choose CPU, set `VOICE_STUDIO_DEVICE=cpu` before launching. CPU generation is substantially slower. GPU out-of-memory failures preserve completed chunks and show recovery instructions.

## Daily workflow

**Voice references:** WAV, MP3, M4A, FLAC and OGG uploads; browser microphone recordings use WebM/Opus or the browser’s supported format. Recording supports pause/resume, a timer and live waveform. File size limit is 100 MB, uploaded duration limit is 10 minutes, saved reference trim is 1–30 seconds. Recommended reference: 6–15 seconds of clean speech in your selected language without music, other speakers, or clipping. Original files are retained unchanged. Optional processing includes DC removal, edge-silence trimming, gentle stationary-noise reduction and volume normalization.

**Profiles:** Create, rename, reuse and delete profiles. Add several recordings to a profile and select one active reference; references are not concatenated or mixed. The English Chatterbox model uses the first 6 seconds for speech prompting, first 10 seconds for acoustic context, and the selected recording for speaker embedding. Embeddings/conditionals are cached in memory, not persisted as unsafe pickle files. Each generation saves a private reference snapshot so retries remain independent of profile edits. Deleting a profile also removes its generations and snapshots.

**Scripts:** TXT import, counts, paragraph recognition, undo/redo and browser-local draft saving. Separate paragraphs with a blank line. Up to 100,000 characters / 12,000 words are accepted, enough for approximately 60 minutes at typical narration speed. Duration is an estimate, not a promise. Very long scripts take time proportional to inference speed.

**Controls:** English and Telugu. Expressiveness and CFG guidance are Chatterbox parameters. Speaking speed is pitch-preserving FFmpeg `atempo`, not a model emotion parameter. Sentence and paragraph pauses insert explicit silence between chunks. Styles such as “educational” are not claimed as supported model controls. Hindi is not enabled. Telugu uses its own trained model; English uses the original English engine.

**Appearance:** Use **Dark mode** or **Light mode** at the bottom of the sidebar. The button names the mode it will switch to. Your choice is restored on reload; switching also works for the current session if browser storage is unavailable. Short or zoomed windows can scroll the sidebar to reach its controls.

**Generation:** Conservative sentence splitting with a 260-character chunk cap. The same reference and repeatable per-chunk seeds are used throughout. Progress shows completed chunks; ETA begins only after measuring inference. Cancellation takes effect between model calls, so the current chunk is allowed to finish. Failed/interrupted jobs resume with existing chunks. Expand Paragraphs & saved chunks to regenerate an individual paragraph. Regeneration increments the seed and invalidates only that paragraph and the final exports.

**Output:** Seekable waveform, playback speed and volume, native 24 kHz PCM 24-bit WAV, MP3 at 128/192/256/320 kbps, optional two-pass −16 LUFS mastering and SRT export. SRT timestamps use the generated chunk’s measured duration and known inserted pauses; text alignment *within* a chunk is estimated, not ASR/word alignment. Mastering and speed processing retain the model’s waveform; no watermark removal is performed. Audition pronunciation, accent, pacing and speaker similarity before use.

## Data and security

- `data/studio.sqlite3`: profiles, references, job scripts/settings, chunk status and history.
- `data/references/<id>/`: original, decoded and processed recordings.
- `data/jobs/<id>/`: private reference snapshot, generated chunks, final audio and subtitles.
- `models/chatterbox/`: English weights and pinned revision manifest.
- `models/chatterbox-telugu/`: Telugu weights, tokenizer, model card and checksum manifest.
- `data/server*.log`: local application logs. `data/environment.json`: hardware verification.
- Draft script and theme/profile selection are in this browser’s localStorage.

The server binds to **127.0.0.1**, checks Host and Origin headers, and requires a custom header on mutation requests to prevent cross-site form submissions. Media paths are built from validated database IDs and fixed filenames. FFmpeg decodes local files with network protocols disabled for uploads. This is a single-user application; do not expose the server to a LAN or public internet. There is no authentication layer intended for remote deployment.

Use the application’s delete controls for complete removal of a profile or generation. To wipe all studio content, stop the app and delete its `data` folder, and clear this site’s browser storage. Model weights and software can be retained for reuse. Unfinished uploaded references are deleted when their editor closes normally; after an unexpected browser crash, orphaned upload files can remain under `data/references` until a full data wipe.

## Development and tests

```powershell
.venv\Scripts\python.exe -m pytest tests -q
cd frontend
npm.cmd test
npm.cmd run build
```

For frontend development run `.venv\Scripts\python.exe -m backend.serve` from the project root and `npm.cmd run dev` in `frontend`. Vite binds to 127.0.0.1:5173 and proxies `/api` to the backend. Production `start.bat` serves the compiled frontend, so run `npm.cmd run build` after frontend edits.

Real inference check, after setup:

```powershell
.venv\Scripts\python.exe scripts\verify_environment.py --torch --output data\environment.json
.venv\Scripts\python.exe scripts\smoke_inference.py path\to\your-reference.wav --output data\smoke.wav
```

See [MODEL_DECISIONS.md](MODEL_DECISIONS.md), [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md), [TROUBLESHOOTING.md](TROUBLESHOOTING.md), and [VALIDATION.md](VALIDATION.md) for licenses, tradeoffs, verification results and remaining acceptance checks.

The batch launchers use PowerShell execution-policy bypass **for their process only**. They do not alter system execution policy, firewall, antivirus, privacy settings or GPU drivers.
