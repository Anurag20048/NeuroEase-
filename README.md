# NeuroEase

NeuroEase is an offline Windows accessibility application under development. This update extends the existing source with native MediaPipe Tasks video inference, gaze calibration, hand input, and Vosk speech recognition. Windows input, live webcams, and live microphones still require Windows acceptance testing.

## Run the updated source

Extract the ZIP, open Command Prompt in the `NeuroEase` folder, and run the following with **64-bit Python 3.11** installed.

```bat
scripts\setup_environment.bat
.venv\Scripts\python.exe scripts\download_models.py --speech
scripts\run_dev.bat
```

Model downloads require internet for setup. Native inference uses local model files after setup. Omit `--speech` to download only the two vision models. Camera frames, recognition audio, and dictation text are not recorded by the application. Settings, calibration, and rotating diagnostic logs live in `%LOCALAPPDATA%\NeuroEase`.

## Use visual input

1. Start the camera. Index 0 is the default. Switch the camera index only after stopping capture.
2. For **Eye** or **Combined**, select five- or nine-point calibration. Look directly at each dot and keep your head still. The displayed RMS describes fit to the calibration samples. Accuracy on new targets requires separate measurement.
3. Select a mode and enable controls. **Eye** moves and dwell-clicks. **Hand** controls the pointer and gestures. **Combined** uses gaze to move the pointer and hand gestures for actions.
4. Point with the index finger to move. Pinch the thumb with the index finger for left click or middle finger for right click. Hold index and middle fingers up and move vertically to scroll. Hold a fist to start dragging, point to move in Hand mode, then hold a fist again to release.
5. Press **Ctrl+Alt+Esc** on Windows to pause system input. Esc within NeuroEase also pauses controls. Tracking loss, stale frames, and low light clear pending visual actions and release any held drag.

Preview mode keeps the original launcher and its pointer-dwell settings. Display mapping uses the primary screen. The hand score is the model's handedness classification confidence, and the fuzzy quality display comes from measured lighting, frame processing time, and pointer movement.

## Use offline voice

With the English Vosk model downloaded, leave the microphone index blank for the system default or use **Find microphones** to identify an input. Start voice and enable controls. Say **Hey Neuro Ease** followed by a command, either in the same phrase or within five seconds.

- **Open Notepad**, **open calculator**, **open File Explorer**
- **Click**, **right click**, **scroll up**, **scroll down**
- **Switch window**, **show desktop**, **go back**, **go forward**
- **Start dictation**, **stop dictation**
- **Pause controls**, **resume controls**, **emergency stop**

Dictation enters recognized text in the focused Windows app. To switch out of dictation, use the wake phrase before the stop command. After an emergency stop, re-enable from the application. **Speak voice status** uses an installed Windows voice for status feedback.

## Tests and packaging

```bat
scripts\run_tests.bat
```

Real inference tests also require the models and sample images and WAV described in [development progress](docs/DEVELOPMENT_PROGRESS.md). With NSIS installed and `makensis.exe` on PATH, `scripts\build_release.bat` is the Windows packaging entry point. The intended output is `release\NeuroEase_Setup_v1.0.0.exe`. The packaging config, installer, clean install, and uninstall require verification on Windows. See [third-party notices](THIRD_PARTY_NOTICES.md) before distributing a bundled build.

## Jarvis-style voice feedback

Start voice, then enable controls. Spoken feedback starts enabled and can be toggled with **Speak voice status**. Both **Hey Jarvis** and **Hey Neuro Ease** use the local English Vosk model and send fixed, allowlisted commands through the existing decision gate.

Examples: **Hey Jarvis, open Notepad**, **open Downloads**, **open Documents**, **open Settings**, **open browser**, **check battery**, **what time is it**, **what is today's date**, and **start study mode**. Study mode requests Notepad and the Documents folder. Recognition and speech synthesis run locally. Opening the browser requests Google and therefore requires connectivity to load the page.

Windows speech and actions require a live Windows test. The 29-test local suite passed 27 tests and skipped two optional native model fixture tests.

### Start without clicking the controls

Run `scripts\run_dev.bat --hands-free` to start the microphone immediately. The app starts with desktop actions paused. After **Microphone ready**, say **Hey Jarvis, start hand control** to open the camera and enable the hand pointer, or **Hey Jarvis, start controls** for voice only. Say **Hey Jarvis, switch to voice mode** to disable visual cursor control. **Pause controls** pauses actions. **Emergency stop** requires manually selecting **Enable controls** to unlock.
