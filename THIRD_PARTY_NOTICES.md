# Third-party notices

## Optional Volt engine

Weights: [openarcane/Volt-TTS](https://huggingface.co/openarcane/Volt-TTS), pinned revision `57319e57c7dd9643e82e8021668c8e1aaec1187c`, published under Apache-2.0. The model is an Indic adaptation of Qwen3-TTS. Runtime: [QwenLM/Qwen3-TTS](https://github.com/QwenLM/Qwen3-TTS), `qwen-tts==0.1.1`, Apache-2.0. Its dependencies retain their own licenses. The setup retains the model card and package distribution notices locally; weights are not distributed in this repository. The publisher documents training data sources and associated licenses in its model card.

Volt is a different model and does not use Chatterbox's Perth watermarker. The Classic and voice-conversion paths retain their original watermarking behavior. Generated recordings are synthetic audio, not original performances by the reference speaker.

## Chatterbox

Code: [resemble-ai/chatterbox, v0.1.2](https://github.com/resemble-ai/chatterbox/tree/v0.1.2). Weights: [ResembleAI/chatterbox](https://huggingface.co/ResembleAI/chatterbox). Both are published under MIT; the actual weight repository’s model card was checked, not merely the GitHub repository license. The exact downloaded weight revision is recorded in `models/chatterbox/manifest.json` and the upstream card is retained alongside the weights. Retain the upstream license notices when redistributing dependencies or weights.

Chatterbox’s Perth watermarking is kept enabled. This application does not contain watermark-stripping logic. Time stretching and lossy encoding can affect the robustness of any audio watermark; detection quality should not be assumed from file creation alone.

## Inference-test audio

The reference `data/samples/librispeech-1688-142285-0007.wav` is the LibriSpeech utterance **1688-142285-0007**, distributed by PyTorch as the example in its [CUDA CTC tutorial](https://docs.pytorch.org/audio/2.8.0/tutorials/asr_inference_with_cuda_ctc_decoder_tutorial.html). It is downloaded from the documented `tutorial-assets/ctc-decoding/1688-142285-0007.wav` asset path.

Source corpus: **LibriSpeech**, by Vassil Panayotov, Guoguo Chen, Daniel Povey and Sanjeev Khudanpur, derived from LibriVox audiobooks. [OpenSLR resource 12](https://www.openslr.org/12) specifies **Creative Commons Attribution 4.0** ([license](https://creativecommons.org/licenses/by/4.0/)). The unmodified example is used only as a technical reference for an explicitly labeled synthetic inference test. Any speech produced with it is AI-generated test audio, not an original recording or an endorsement by its source speaker.

The reference does not establish similarity to the user’s voice or Indian English accent preservation.

## Other components

Voice to Voice uses Resemble AI's MIT-licensed Chatterbox 0.1.2 voice-conversion code and the existing S3Gen weights. The built-in Perth watermarker is retained. Its local timing test derives a short MP3 from the FLEURS sample credited below (excerpted with added silence) and converts it to the licensed LibriSpeech test voice credited above. These technical test outputs are synthetic and do not represent the user or endorsements by either source speaker.

React, Vite, Tailwind, Lucide, WaveSurfer, FastAPI, PyTorch, SoundFile, Librosa and their dependencies retain their respective licenses. FFmpeg is discovered on PATH rather than redistributed here; the user’s FFmpeg build determines its applicable LGPL/GPL notices. Dependency packages include upstream license files in the isolated Python environment and `frontend/node_modules`.

## Telugu model and multilingual runtime

Telugu adaptation: **Shankar Pandala**, [Chatterbox-Telugu](https://huggingface.co/shankarpandala/chatterbox-telugu), revision `d4341468c1738ea669ef096baccecc68cc8ba9f3`, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). It is a derivative of **Resemble AI Chatterbox Multilingual**, © Resemble AI, MIT. The bundled voice encoder and S3Gen acoustic weights remain under MIT. The downloaded upstream model card is retained; keep its notices and attribution when redistributing. This application adds a local loader for the expanded Telugu vocabulary without modifying the checkpoint weights.

Multilingual runtime: **Resemble AI**, [chatterbox-tts 0.1.6 on PyPI](https://pypi.org/project/chatterbox-tts/0.1.6/), MIT, extracted unchanged into `.runtime/chatterbox-multilingual-0.1.6`. Its wheel contains the license notice. The English runtime continues to use version 0.1.2. Perth watermarking remains enabled in both engines.

The model author credits **Google FLEURS**, Conneau et al., *FLEURS: Few-shot Learning Evaluation of Universal Representations of Speech* (2022), and **AI4Bharat IndicVoices-R**, Sankar et al. (2024), both CC BY 4.0. Dataset references are in the retained model card.

## Telugu inference-test reference

`data/samples/fleurs-telugu-1519.wav` is the unmodified Google FLEURS `te_in` validation row with ID **1519**, obtained from the [Google FLEURS dataset](https://huggingface.co/datasets/google/fleurs), CC BY 4.0. Source metadata and transcription are retained in `data/samples/fleurs-telugu-rows.json`. Credit: **Alexis Conneau, Min Ma, Simran Khanuja, Yu Zhang, Vera Axelrod, Siddharth Dalmia, Jason Riesa, Clara Rivera and Ankur Bapna**, FLEURS (2022). This reference is used for an explicitly labeled synthetic technical test, not as the user's voice or an endorsement by the source speaker. The test profile keeps the FLEURS attribution in its name. The generated sample is synthetic speech, not a source recording.
