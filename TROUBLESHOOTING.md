# Troubleshooting

**Setup cannot reach package repositories:** Setup needs internet for official PyTorch/PyPI/npm/Hugging Face downloads. Rerun setup after connectivity is restored. Finished files are reused. The model downloader records its revision and retains resumable cache files. Do not install Torch 2.6 to satisfy Chatterbox’s upstream metadata pin.

**No kernel image / RTX 50-series incompatibility:** Run the project’s environment verifier. The intended pair is Torch/Torchaudio 2.8.0 from the **cu128** index. CUDA 12.6 or older wheels are not the selected Blackwell build. `nvidia-smi` reports the maximum driver-supported CUDA runtime, not the version bundled in PyTorch. Setup does not modify the driver. If the driver itself is too old, install an appropriate official NVIDIA driver manually.

**Out of memory:** Close GPU-intensive software, use a clean short reference, and retry the job. Completed chunks are reused. Use Settings → Release memory when idle. For explicit CPU mode, run `set VOICE_STUDIO_DEVICE=cpu` in Command Prompt before `start.bat`. CPU synthesis may be slow. Avoid running multiple studio servers or model smoke tests simultaneously.

**Model load fails:** Check `models/chatterbox` contains `ve.safetensors`, `t3_cfg.safetensors`, `s3gen.safetensors`, `tokenizer.json` and the manifest. Rerun setup. Missing Perth watermark dependencies must be fixed, not bypassed. This project pins setuptools 80.9.0 because Perth 1.0.1 imports `pkg_resources`. Review `data/server-error.log`.

**Microphone unavailable:** Open the app at `http://127.0.0.1:8765` in a recent Edge or Chrome. Grant microphone access when the browser requests it. Verify the intended input device in your browser/OS. Voice Studio does not change system privacy settings. Close applications holding the microphone exclusively, or upload a recording. The page records only after you press Record.

**Poor resemblance or accent:** Choose a quiet 6–15 second sample of one speaker in the selected output language (English or Telugu). Do not use music, reverb, clipped audio, whispering or several speakers. Put representative speech at the beginning; model acoustic/speech prompting uses only the opening seconds. Try moderate expressiveness and guidance, then audition. Strong accent matching is not guaranteed or tested without your sample.

**Repeated words or missing punctuation:** Try regenerating the affected paragraph with another seed, reduce expressiveness, and use shorter sentences. This is generative speech and can mispronounce names or numbers. Edit pronunciation spellings intentionally in your script as needed.

**App will not open:** Run setup once, then start. Port 8765 must be available. Logs are in `data/server.log` and `data/server-error.log`. The start/stop scripts do not kill unrelated Python or Node processes. For development, port 5173 is used by Vite only.

**Frontend edits do not appear:** Run `npm.cmd run build` in `frontend`, then refresh. Start serves the compiled frontend from `frontend/dist`.

**Chrome appearance does not update:** After updating/rebuilding the frontend, press **Ctrl+Shift+R** once at `http://127.0.0.1:8765`. Use **Dark mode** to turn the dark palette on and **Light mode** to turn it off. If the sidebar is taller than the browser window, scroll inside it. The appearance preference belongs to this browser and site address; `localhost`, `127.0.0.1`, and the development port have separate saved preferences.

**An interrupted job remains incomplete:** Open Generation History, select the job, and Resume from saved chunks. If cancellation was requested, allow the active model call to finish; cancellation is intentionally cooperative to avoid corrupting a chunk.

**Subtitles do not match every word:** SRT is explicitly estimated alignment. Boundaries come from generated chunk durations, but no ASR/forced aligner is included. Adjust in your video editor for publication.

**Deleting a profile is blocked:** Finish or cancel any generations using it. Deleting a voice deletes its original references, processed references, generation reference copies, audio and history. This prevents hidden retained copies of a deleted voice.

**PowerShell script blocked by policy:** Batch files request execution-policy bypass for their own process only; no system policy is changed. If your organization prohibits that, use your approved script process or run the documented Python/npm commands directly. Do not weaken system security settings.


**Telugu is missing from the language list:** Rebuild the frontend with `npm.cmd run build` in `frontend`, restart the local server, and refresh the page. Select **Telugu · తెలుగు** under Language.

**Telugu says setup required:** Run `setup-telugu.bat` once, or `setup-telugu-background.bat` for a separate background download. It downloads approximately 3.2 GB and retains completed files. Check `data/setup-telugu-status.json`, `data/telugu-download.log`, and `data/telugu-download-error.log`. If Windows was restarted, rerun the background launcher to resume; a stale status file alone does not mean its process is still running. Refresh the app or press **check again** after setup completes.

**Telugu output has the wrong accent:** Use a clean Telugu reference and write the script in Telugu characters. Romanized text is not an automatic transliteration feature. The engine reads text; it does not translate English into Telugu. Mixed-language words, names and numbers may need spelling adjustments and listening review.

**Switching languages takes time:** Only one model occupies GPU memory at a time. The first generation after switching loads that language's weights; later generations reuse the loaded model. The selected language is saved with each job, so resuming an old English job automatically uses English even when the current editor is set to Telugu.

**Telugu text gives an English-language error:** Refresh with Ctrl+Shift+R to load the updated interface. Telugu script now selects Telugu automatically. If you manually switch back to English, select **Use Telugu** beside the language controls. Older clients receive a clear API error instead of sending Telugu text to the English model.

**Older Telugu jobs failed with “index out of range in self”:** Update and restart the app, then open the failed job in Generation History and choose **Resume from saved chunks**. The Telugu loader now removes unsupported acoustic tokens before decoding, while keeping completed chunks. A different model failure may still need the specific error shown in the job.

**Voice to Voice is missing or says setup required:** Rebuild the frontend and restart the backend after updating. Voice conversion reuses the English acoustic model installed by `setup.bat`. The Telugu TTS model is not needed for conversion because the input is speech rather than text.

**Reference video fails:** Use MP4, MOV, MKV or WebM with a readable audio track, at most 100 MB and 10 minutes. A silent video cannot be converted. The output is WAV/MP3 audio; it does not replace the video track. Some browsers cannot preview every container even when local conversion supports it.

**Converted delivery differs from the reference:** The original duration and detected gaps are preserved, but speech synthesis can change pronunciation or expression within a segment. Use clear narration with one speaker, avoid music, and use a clean target-voice sample. This feature does not isolate voices or music. Listen to the source and result using **Compare with the original**.

**Tenglish is missing:** Rebuild the frontend, restart the local app, then press Ctrl+Shift+R. Select **Tenglish** in the sidebar. This section has a separate draft; it does not replace the text in Voice Studio.

**Tenglish Generate is disabled:** Add text, choose a saved voice, and ensure `setup-telugu.bat` has finished. The reason appears beside the button. **Check again** refreshes model availability. Wait for an active Tenglish job to finish or cancel before starting another.

**Mixed words sound unnatural:** Start with Conversational delivery and a clean mixed Telugu/English voice reference. Use Telugu characters for Telugu, English for English, punctuation for phrasing, and blank lines for paragraph breaks. Try a phonetic spelling for names or abbreviations, or **Try another take**. The presets adjust existing synthesis controls; neither a new seed nor a preset guarantees better pronunciation or a human-sounding result.


**Hinglish is missing:** Rebuild the frontend, restart the local app and press Ctrl+Shift+R. Open **Hinglish** in the sidebar. Its draft is separate from Tenglish and Voice Studio.

**Hinglish says setup required:** It uses the Hindi capability of the same multilingual files as Tenglish. Run `setup-telugu.bat`, or `setup-telugu-background.bat` for an independent download, then select **Check again**. No additional download is needed if the shared model is already installed. Restart the backend after updating so `/api/health` includes Hindi.

**Hindi words are read incorrectly:** Write Hindi in Devanagari and English words in English. Romanized Hindi is not automatically transliterated. Start with Conversational delivery and a clear Hindi/English sample of your voice. Use punctuation and paragraph breaks; spell names phonetically when necessary. Pronunciation and voice similarity vary; another take is an alternative, not a guaranteed improvement.


**Buzz or hiss across voices:** Refresh the updated interface. New generations use Balanced noise reduction by default. For older outputs, open the result from History and select **Clean up audio**. A new cleaned take is saved; compare it with the previous WAV. Try Strong if necessary, then return to Balanced if consonants sound softened. This is local signal processing, not a speech rewrite.

**Output is quieter after the update:** Normalization no longer applies unlimited gain to a very quiet recording. It aims for −16 LUFS with a maximum 12 dB boost and peak headroom, retaining vocal dynamics. The saved reference is gently leveled in a separate conditioning copy for new generations. A clean recording with a healthier microphone level still gives the model better information than a faint, noisy recording.

**Cleanup says original speech chunks are missing:** It requires the job's cached speech. Generate a new take with noise reduction enabled. If the chunks exist, cleanup does not need the model installed or loaded.

**Timing after cleanup:** Voice to Voice retains the exact number of source frames. Text narration with a non-1× speed can differ by a few milliseconds because pitch-preserving tempo processing matches waveform periods. Subtitles are recalculated and remain estimates.
