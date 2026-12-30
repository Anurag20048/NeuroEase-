# NeuroEase

A Windows accessibility application that uses webcam gaze, hand gestures and offline speech to control the pointer and enter text.

**Tech stack**  OpenCV · MediaPipe Tasks · Vosk · Tkinter · Windows APIs

## What to try

1. Start the camera in **Preview** to check tracking before enabling desktop input.
2. Select **Hand** and enable controls. Point with the index finger to move, pinch thumb and index to click, or pinch thumb and middle finger to right-click. Move two fingers vertically to scroll. Hold a fist to toggle dragging.
3. For **Eye** or **Combined**, complete five- or nine-point calibration. Eye mode supports dwell clicks. Combined mode uses gaze for pointing and gestures for actions.

Press **Ctrl+Alt+Esc** to pause automation on Windows. **Esc** works while the application has focus.

## How it works

A [shared camera worker](neuroease/vision.py) processes face and hand landmarks. The [interaction logic](neuroease/interaction.py) translates observations into pointer actions. The [voice router](neuroease/voice.py) separates commands from dictation. The [decision manager](neuroease/decision.py) checks timing and suppresses duplicate clicks.

## Run locally

Use 64-bit Python 3.11, a webcam and a microphone. Initial setup downloads the models. Recognition runs locally after setup. Use Git and Windows Command Prompt.

```cmd
git clone https://github.com/Anurag20048/NeuroEase-.git
cd NeuroEase-
scripts\setup_environment.bat
.venv\Scripts\python.exe scripts\download_models.py --speech
scripts\run_dev.bat
```

### Voice startup

Run `scripts\run_dev.bat --hands-free` to start the microphone with desktop actions paused. Wait for **Microphone ready**, then say **Hey Jarvis, start hand control** or **Hey Jarvis, start controls** for voice only.

| Spoken command after the wake phrase | Effect |
| --- | --- |
| Open Notepad | Launch the editor |
| Start dictation | Type speech into the focused application |
| Stop dictation | Return to command mode |
| Switch to voice mode | Disable visual pointer control |
| Pause controls / resume controls | Suspend or resume automation |
| Emergency stop | Require manual reactivation |

Use **Hey Jarvis** or **Hey Neuro Ease** before each command, including stop dictation. Toggle spoken responses with **Speak voice status**.

## Verification

Run the suite from the repository root. Native inference tests also require the [sample fixtures](docs/DEVELOPMENT_PROGRESS.md).

```cmd
scripts\run_tests.bat
```

## Scope and limitations

The main branch maps the primary display. Live webcam, microphone and Windows input behavior require hardware testing. [Pull request #1](https://github.com/Anurag20048/NeuroEase-/pull/1) contains separate touchpad and hand-dwell work.

For packaging, install NSIS, put `makensis.exe` on PATH and run `scripts\build_release.bat`. Verify clean installation and uninstallation on Windows and review [third-party notices](THIRD_PARTY_NOTICES.md) before redistribution.

## Author

[Anurag Pareek](https://github.com/Anurag20048)
