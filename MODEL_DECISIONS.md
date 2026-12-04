# Engine selection

English selection reviewed 1 December 2026; Telugu added 2 December 2026. Both selected models are stored locally and loaded one at a time.

| Candidate | Weight license checked | Decision |
| --- | --- | --- |
| Original Chatterbox English, 500M | MIT on the [actual ResembleAI weight repository](https://huggingface.co/ResembleAI/chatterbox) | Selected. Genuine zero-shot reference conditioning, native expressiveness/CFG controls, 24 kHz audio, and built-in Perth watermarking. |
| F5-TTS | CC BY-NC 4.0 on [SWivid/F5-TTS weights](https://huggingface.co/SWivid/F5-TTS) | Not selected for a monetized YouTube workflow under the published noncommercial weights license. |
| Fish S1-mini, 500M | CC BY-NC-SA 4.0 on [fishaudio/s1-mini weights](https://huggingface.co/fishaudio/s1-mini) | Not selected for the requested commercial workflow. Also gated, unlike the account-free selected download. |
| Chatterbox Turbo, 350M | Available within the Chatterbox family | Potential future adapter for lower latency. The English original is the initial baseline because it exposes the requested native expressiveness controls. Not downloaded or benchmarked. |

This is a practical license/architecture evaluation, not a fabricated listening benchmark. No comparative quality or speed scores are asserted for engines that were not run. Naturalness, accent preservation and speaker similarity depend on the reference. Indian English must be auditioned using the user’s own sample; availability of an English model does not prove an accent match. Hindi support exists in other Chatterbox variants, but that does not make it supported by the selected English weights. Telugu uses a separately trained adaptation, described below.

## CUDA and versions

[PyTorch 2.7 introduced Blackwell support and CUDA 12.8 wheels](https://pytorch.org/blog/pytorch-2-7/). The project uses the subsequent [official PyTorch 2.8.0 / Torchaudio 2.8.0 CUDA 12.8 Windows build](https://pytorch.org/get-started/previous-versions/), which retains the Torchaudio interfaces used by this Chatterbox release. The installed driver is checked at setup; CUDA matrix/convolution tests and a real model inference are required before compatibility is reported as tested.

Chatterbox 0.1.2’s declared Torch 2.6 pin is intentionally overridden without changing model code. Its remaining direct dependencies are explicitly versioned in `requirements.txt`. This avoids both silent downgrades and installing an arbitrarily new model/Transformers combination. This is a tested integration choice rather than a claim of upstream support for this exact Windows stack.

The model’s native decoder runs in FP32. No unsupported FP16/BF16 conversion is forced. Memory is controlled through a single lazy model instance, sequential generation, bounded reference lengths, inference mode, streaming output assembly and explicit unloading. CPU fallback is available when no CUDA device exists; an out-of-memory failure requires the user to close other GPU apps or select CPU on restart, rather than unexpectedly committing to a very slow hour-long CPU job.

## Interfaces and reproducibility

`backend/engine.py` defines an `InferenceEngine` protocol and a Chatterbox adapter. The model is always loaded from `models/chatterbox`; runtime calls do not fetch weights. The download manifest pins the first selected Hugging Face commit and only the four English assets plus model card are fetched. The built-in default voice conditioning file is intentionally omitted because every generation requires the user’s own selected reference.

Each persisted job records model identifier, reference, script, language, speed, expressiveness, guidance, pause durations, seed and mastering option. Individual chunk WAVs are atomically committed before SQLite marks them complete. Process interruptions leave durable completed chunks. Final WAVs are atomically replaced after assembly. MP3 exports are cached by bitrate and invalidated after regeneration.

No fine-tuning, cloud API, arbitrary speaker embedding import, unsupported emotion selector, or synthetic demo output is used.

## Telugu adaptation (2 December 2026)

Selected [shankarpandala/chatterbox-telugu](https://huggingface.co/shankarpandala/chatterbox-telugu), revision `d4341468c1738ea669ef096baccecc68cc8ba9f3`. It extends the multilingual Chatterbox text vocabulary to 2,521 tokens, including Telugu script and `[te]`, and supplies merged Telugu T3 weights. The author publishes the adaptation under CC BY 4.0 and the unchanged base acoustic stack under MIT. Its documented training sources are Google FLEURS and AI4Bharat IndicVoices-R. This is a community adaptation, not an official Telugu release from Resemble AI; its quality needs listening assessment.

The local loader uses checksum-pinned Chatterbox 0.1.6 code from PyPI in an isolated module namespace. It constructs T3 with the actual expanded vocabulary and enables the multilingual alignment path, reads checkpoint tensors with safetensors / `torch.load(weights_only=True)`, and uses the Telugu tokenizer without initializing unrelated Chinese/Japanese language tools. It never calls `from_pretrained` or executes code from the model repository. Built-in Perth watermarking is retained. English stays on the previously tested Chatterbox 0.1.2 code and original English weights.

The Telugu loader also filters generated acoustic IDs to S3Gen's actual 0–6560 vocabulary, after truncating at EOS. The pinned runtime previously removed only BOS/EOS, allowing unused T3 output IDs such as 7251 to crash the decoder on some short sentences. This applies the same acoustic-range restriction used in upstream [English synthesis](https://github.com/resemble-ai/chatterbox/blob/master/src/chatterbox/tts.py) inside the private Telugu namespace, without modifying the downloaded runtime or model weights. Empty output gives a clear retry message.

## Reference-performance voice conversion

The separate Voice to Voice workflow uses `chatterbox.vc.ChatterboxVC` from the installed 0.1.2 package, with the existing local `s3gen.safetensors` weights. This follows the upstream [voice-conversion interface](https://github.com/resemble-ai/chatterbox/blob/master/example_vc.py), which takes source speech and a target-voice recording. There is no ASR or text-synthesis pass, and no new remote model is fetched.

RMS analysis finds speech regions with 80 ms context; gaps of at least 200 ms between padded regions remain silent. Regions longer than 15 seconds are split near a quiet boundary between 12 and 15 seconds to bound GPU usage. Converted speech is fitted to the source sample count with FFmpeg `atempo`, then assembled with the original silent intervals. This preserves the decoded source timeline, not guaranteed word-level alignment or an exact acting performance. Audio with background music can defeat silence detection; source separation is not included. The same persisted job queue provides cancellation, restart recovery, resume, history, and exports. The conversion model is unloaded before either TTS model loads.

## Mixed-language Tenglish section

Tenglish reuses the pinned Telugu adaptation: its retained model card explicitly describes Telugu/English code-switching, with both scripts supplied together using `language_id='te'`. The application preserves the mixed text and processes each bounded sentence chunk through that model; it does not splice English-engine words into Telugu audio or translate the script.

`POST /api/jobs` accepts `mode='tenglish'`, enforces the Telugu language server-side, and persists `kind='tenglish'` with the voice snapshot, original script and actual settings. The queue, exports, cancellation, resume and paragraph regeneration are shared with existing narration. The frontend separates drafts and routes history back to the correct section.

Conversational starts at speed 1.0, expressiveness 0.5, CFG 0.5, sentence pause 0.2 s and paragraph pause 0.55 s. Calm uses 0.95 / 0.35 / 0.5 / 0.3 s / 0.7 s; Expressive uses 1.0 / 0.65 / 0.45 / 0.2 s / 0.55 s. These are transparent starting presets of supported controls, not newly trained emotion modes or measured naturalness improvements. Alternate takes increment the seed and use the current editor text and selected voice.

The stock [Chatterbox multilingual language list](https://github.com/resemble-ai/chatterbox) does not include Telugu; adding a UI language code alone would not provide Telugu synthesis. [Maya 2 Native](https://huggingface.co/maya-research/maya2-native) supports Telugu but documents approximately 9.2 GB single-seat loading peak plus context, above this laptop's 8 GB GPU. [IndicF5](https://huggingface.co/ai4bharat/IndicF5) supports Telugu but requires a reference transcript and gated model access. The selected adaptation fits the existing reference-only workflow and does not require an account.

Downloaded runtime and model revisions, file list and checkpoint SHA-256 hashes are recorded in `models/chatterbox-telugu/manifest.json`. Resumption always selects the model recorded by the job's language. Switching releases the previous engine and its reference conditionals before loading the other engine. Saved profiles and English generations are not migrated or overwritten.


## Hindi and Hinglish

Hindi uses the retained Hindi capability in the existing pinned `shankarpandala/chatterbox-telugu` checkpoint (`d4341468c1738ea669ef096baccecc68cc8ba9f3`), through the isolated multilingual 0.1.6 runtime and `language_id="hi"`. The [adaptation model card](https://huggingface.co/shankarpandala/chatterbox-telugu) states that it retains the base multilingual ability; [Chatterbox](https://github.com/resemble-ai/chatterbox) lists Hindi among its supported languages. This is reuse of a Telugu adaptation's Hindi capability, not a separately trained Hinglish model or the unmodified official checkpoint. Existing CC BY 4.0/MIT attribution and Perth watermarking apply.

The local tokenizer must contain `[hi]`, `[en]` and `[te]` and match the 2521-token adaptation. Hindi requests select the Hindi tag while preserving mixed text; the server enforces this for `mode=hinglish`. Hindi and Telugu share files on disk, with only one language engine loaded at a time. No extra multi-GB download is required on an existing Tenglish installation. The standard English model is unchanged.

Tenglish and Hinglish share a frontend component with explicit language configuration, distinct element IDs, draft/settings keys, jobs and history routing. Both expose the same transparent parameter presets. Hindi in Devanagari with English Latin text is supported; translation and Romanized-Hindi transliteration are not implemented. Real synthesis/export checks do not establish human naturalness or speaker-similarity scores.


## Audio cleanup and gain control

The local SciPy processor uses a zero-phase 45 Hz high-pass, then a bounded, smoothed STFT spectral mask. It learns a noise estimate only when low-energy frames are at least 8 dB below speech-energy frames; otherwise it skips spectral subtraction to avoid learning steady vowels as noise. Balanced and Strong have amplitude-gain floors of 0.35 and 0.18, with time/frequency smoothing, not a hard silence gate. Each processed chunk retains its sample count and alignment. Eight-millisecond cosine edge ramps reduce boundary clicks. These operations target stationary noise; they are not a neural speech-restoration or naturalness-scoring model.

Clean reference conditioning uses Balanced processing and a bounded gain toward −23 dB RMS, with an 18 dB gain cap and peak headroom. It writes `conditioning-v1.wav` alongside the unchanged `reference.wav` snapshot. Conversion input gets the same gentle processing when cleanup is enabled. Original source audio stays available for comparison.

[FFmpeg's loudnorm analysis and alimiter](https://ffmpeg.org/ffmpeg-filters.html) supply integrated-loudness/true-peak measurements and final peak limiting. Mastering uses one linear gain, capped at +12 dB and limited by measured headroom; limiter automatic makeup gain is disabled and lookahead latency is compensated. This replaces unrestricted loudness boosts and independent per-conversion-chunk peak scaling. The built-in Chatterbox watermarking remains enabled; no watermark detection or removal operation was added.

The cleanup endpoint copies cached chunks and reference/source snapshots into a new job, retains a `before-cleanup.wav` comparison, and reassembles the output without inference. Queueing, cancellation, interrupted-job recovery and exports use the existing worker. No model files are required when all chunks are already cached. Repeated cleanup starts from raw cached speech, avoiding cumulative denoising. Original jobs are untouched, and model-dependent pronunciation artifacts may remain.
