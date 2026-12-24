# Subora AI · Windows desktop beta

Create English, Urdu or bilingual subtitles on your PC. The portable edition contains the Windows x64 runtime, multilingual Whisper Tiny and an English-to-Urdu translation model. You can copy the extracted folder by USB. No sign-in or API key.

## Open the portable edition

1. Use **Extract All** and choose a short local path such as `C:\Apps`. Keep the whole Subora folder together. Allow about 1 GB for extracted files in addition to the ZIP.
2. Open **Subora.exe**. If the launcher fails, try **Start.bat**. The build is unsigned. Verify the source if you are unsure about running it.
3. Home should list **tiny** and **urdu**. Keep GPU acceleration off on older or Intel-only laptops. **Check.bat** exercises both models and lists audio outputs. Drag a short speech file onto it to check decoding.
4. Choose English, Urdu or Both at the top. Leave Spoken blank for automatic detection or enter a language code such as en, ko, ja, tr, hi, ar or ur. Detection uses the first speech window and stays fixed per file or live session.

## Watch a downloaded movie

For accurate playback timing, choose **Generate files**, add one or more local movies, choose an output folder and click **Generate**. The first audio track is used. You can also drag files onto the home page. A long movie may take substantial time. The estimate updates after the first minute of media. Stop takes effect between operations. A decoding error ends the batch and preserves previous exports.

Open **Subtitle library** and double-click a job to open its folder. In VLC, choose Subtitle → Add Subtitle File and select the SRT file. In PotPlayer, drag the SRT onto the playing movie. For Urdu use a player and font with right-to-left shaping. Both mode saves English, Urdu and bilingual versions of SRT, VTT and TXT. The original video stays untouched.

## Listen live

1. Select **Live subtitles**. Default output follows the Windows playback endpoint where the driver supports it. To choose another device, click **Refresh outputs** before starting.
2. Click **Start listening**. Once the model is ready, play the movie or podcast. The level meter should move. All programs playing on this output can be captured. Mute alerts and private calls. Subora never asks for microphone access.
3. Change caption size, margin, colour, monitor or opacity in **Appearance**. Disable click-through to drag the floating window. Preview uses a sample phrase. Reset position after changing monitors.
4. Ctrl+Alt+S starts or stops listening, Ctrl+Alt+H toggles visibility, and Ctrl+Alt+U cycles output when idle. Hiding captions does not stop capture. The tray icon has a red indicator while live mode is running. Stop before switching languages. Save session writes elapsed-time captions to the selected output folder. Closing discards unsaved live text.

Live capture uses short windows and may lag, miss words or skip old buffers on slow devices. Use windowed or borderless playback if exclusive fullscreen covers the overlay. If the output device changes and the meter stops, stop, refresh and restart. Some protected or exclusive audio cannot be captured. There is no per-program isolation. Live timestamps follow the session clock, so seeking or pausing a player can affect sync. File mode is better for repeat viewing.

## Offline operation and privacy

Speech recognition, translation and export use local files. Download selected in AI models contacts Hugging Face. Larger models are optional. Import folder accepts a trusted unpacked CTranslate2 model directory matching the selected model. Additional models, preferences and a SQLite index of exported paths live in %LOCALAPPDATA%\Subora. Removing a history entry leaves its files intact. The default export directory is Subora Captions in your home folder. No audio recordings are saved by the app. Choose a local destination outside cloud sync folders for private material.

Automatic captions can be wrong. Tiny is optimized for modest CPUs. Try Base or Small with a known spoken language for improved recognition. Urdu translation goes through English except when Urdu speech can be transcribed directly. Names, negatives, short phrases and mixed languages need review. The app is designed for Windows 10 22H2 or Windows 11 x64 with a modern x86-64 CPU. CUDA mode needs a compatible NVIDIA GPU and matching CUDA 12 and cuDNN 9 libraries.

## Source edition

Install 64-bit Python 3.11 with the Windows py launcher [Python 3.11](https://www.python.org/ftp/python/3.11.9/). Run **Setup.bat** once with internet access. It creates a private environment and downloads Tiny and Urdu into the user model folder. Use **Start.bat** afterwards. The portable edition skips setup. Keep runtime, models, personal media and generated files out of Git.

- main.py implements the PySide6 screens, overlay, hotkeys, tray and library.
- engine.py uses PyAudioWPatch WASAPI loopback, soxr, PyAV/FFmpeg, Silero VAD, faster-whisper, SentencePiece and CTranslate2. No local web server is needed.
- test_app.py checks formats, overwrite protection and GUI navigation. Set TEST_MEDIA to a spoken media file to exercise two full jobs. test_live.py accepts an English speech file and exercises the live queue without opening an audio device. verify.py tests the installed models.
- To rebuild the launcher using Zig 0.13, run the commands below in the source folder. It expects runtime/pythonw.exe beside the source tree inside the runtime directory. For an optional per-user installer, compile Installer.iss in Inno Setup 6.3+ from the full portable folder. The installer script is supplied uncompiled.

```sh
zig rc /fo icon.res app.rc
zig cc -target x86_64-windows-gnu -municode -Wl,--subsystem,windows -Os -s launcher.c icon.res -o Subora.exe
```

## Validation and credits

The developer tested the Python interface headlessly on Linux, using a real English speech fixture from OpenAI Whisper tests. The test covered automatic recognition, Urdu translation, timed file export, repeat batch jobs, re-opening the transcript, overlay visibility and silence. Live replay used recorded speech in place of WASAPI. Windows startup, hotkeys, device switching, player compatibility, GPU operation and multilingual accuracy need testing on the target computer.

Subora source is MIT licensed. Third-party components retain their own terms. The portable package uses CPython 3.11.9 embedded, Windows wheels, dynamically linked Qt/PySide and FFmpeg libraries, [Whisper Tiny](https://huggingface.co/Systran/faster-whisper-tiny), [OPUS-MT Urdu](https://huggingface.co/gaudi/opus-mt-en-ur-ctranslate2) from Helsinki-NLP and Noto Nastaliq Urdu. See OFL.txt, notices, model licenses and package metadata. Qt source is available at https://download.qt.io/archive/qt/6.8/6.8.3/ and PyAV build sources at https://github.com/PyAV-Org/PyAV-Wheels. Review third-party distribution requirements before publishing a binary release.
