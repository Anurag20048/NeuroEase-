# NeuroEase desktop control update

Extract into a new directory and start START_NEUROEASE.bat. Internet is needed for first setup. Start camera, select Touchpad, then Enable controls. Switching mode pauses automation. Use Ctrl+Alt+Esc to stop.

* Touchpad moves the Windows pointer relative to its current position. Move an open palm or point with the index finger. Lift your hand out of view and reposition it to take another stroke. Adjust Touchpad speed as needed.
* With Dwell click enabled, hold the pointer over a button for the saved interval (1200 ms initially). Move at least 24 pixels to rearm. Turn dwell off for pinch-only clicks. Hand mode also supports dwell when pointing with just the index finger. Eye mode requires calibration.
* Pinch thumb and index briefly for left click or thumb and middle for right click. Release between clicks. Use two fingers to scroll, hold a fist to start dragging, point to move and open your hand to drop.
* Click Windows keyboard to launch the Windows on-screen keyboard. Focus your text field and dwell on keys. The voice shortcut "Hey Jarvis, open keyboard" toggles it. Use "Hey Jarvis, double click" on desktop icons.
* Run TEST_DESKTOP.bat after setup to open an independent click counter and typing field. A click sent message indicates input submission. The counter verifies receipt. Test on the primary display in ordinary Windows apps. Elevated, secure, login and custom input surfaces may reject automation.
* Default dwell applies to Hand, Touchpad and Eye. Combined and Auto use hand actions or voice for clicks. Minimize the main window while using Touchpad. No Windows keyboard or mouse driver is installed.

# NeuroEase | Recognition Reliability Development Build

NeuroEase is a Windows desktop interaction application using an ordinary webcam, microphone, and speakers. This source distribution extends the previous Jarvis version in place. It provides eye/gaze cursor control, gesture recognition, offline voice commands and dictation, speech feedback, and a hybrid fuzzy/safety gate. It is not a verified commercial release.

## Quick start (Windows 10/11, 64-bit)

1. Extract the complete ZIP into a new folder. Do not copy files over an old virtual environment.
2. Open the extracted `NeuroEase` folder and double-click **START_NEUROEASE.bat**. Python 3.11 is preferred; the script also tries existing 3.10 and 3.12 interpreters, but their dependencies need local verification. Python 3.13 is excluded by the supplied dependency pins.
3. Initial setup requires internet access to install free packages and download pinned models. No paid service or API key is needed. After setup, recognition runs locally.
4. Use **Vision & gestures** > Start camera. Choose Hand mode and Enable controls.
5. For Eye mode, calibrate using 5 or 9 points and the additional validation targets. Calibration must not be skipped.
6. For voice, go to **Voice & read aloud**, click Start voice, wait until the microphone is active, then enable controls. Say **Hey Jarvis, open Notepad**. If the wake phrase is missed, use Listen once (10s), then say the command. Alternatively try Free speech recognition.
7. Press **Ctrl+Alt+Esc** to stop all automation; after a global/voice emergency stop, use the Enable controls button to unlock.

Manual setup (Windows Command Prompt):

```bat
scripts\setup_environment.bat
.venv\Scripts\python.exe scripts\download_models.py --speech
scripts\run_dev.bat
```

Diagnostics and tests:

```bat
scripts\diagnose.bat
scripts\run_tests.bat
```

## Detection vs recognition troubleshooting

The camera overlay shows actual detected landmarks. The Pose label reports the classified posture even in Preview mode. The active mode status additionally reports timing, fuzzy quality and latest decision outcome/reason. This is not a measured gesture accuracy percentage.

- If the hand is detected but not classified, move closer, keep all fingers in frame, use a simple background and adjust Pinch sensitivity. Handedness score is not used as gesture confidence.
- If a gesture is classified but blocked, check whether controls are paused, a release is required, the frame is stale, or vision quality is low. Point with only the index finger; avoid unintended open-palm gestures.
- If voice audio is detected but the wrong text appears, check the microphone index and meter, use shorter phrases, and try the alternate free-speech decoder or the one-command Listen once button.
- No speech during TTS is accepted as commands. Use the Stop speaking button or emergency shortcut to interrupt audio.
- Dictation types in the focused application; if focus changes, dictation stops to avoid typing into the wrong window. Activate Notepad before saying Start dictation, then dictate. Say Hey Jarvis, stop dictation when finished.
- Webcam gaze estimation depends on calibration, lighting, camera placement and user-specific physiology. It is not professional eye tracker accuracy.

## Gesture and eye controls

| Gesture | Effect |
|---|---|
| Index only | Move cursor |
| Thumb-index pinch | Left click once, hold briefly then release |
| Thumb-middle pinch | Right click once, hold briefly then release |
| Index + middle fingers, move vertically | Scroll |
| Closed fist held briefly | Toggle mouse drag; point to move |
| Open palm | Release drag |
| Stable gaze | Move pointer; dwell-click in Eye, Hand or Touchpad mode when enabled |
| Normal blink or tracking loss | No click; invalidate unsafe pending input |

Modes: **Preview** is camera diagnostics only (original launcher buttons remain available); **Hand** uses finger pointing; **Eye** uses calibrated gaze and optional dwell; **Combined** uses gaze when available and hand pointing as fallback; **Auto** uses hand pointing when present, gaze otherwise. Gaze dwell is intentionally not automatic in Auto mode. Voice can operate in all modes while armed.

## Reading and voice feedback

Say **Hey Jarvis, read this** to request text from the focused Windows accessibility element. Support depends on the application. Select and copy text and say **Hey Jarvis, read clipboard** for explicit clipboard read-out if accessibility text is unavailable. Password UI elements are excluded from direct accessible text reading. Do not request reading of sensitive clipboard content in public. Spoken feedback uses the installed Windows SAPI voices. Raw microphone audio, camera frames and dictated content are not recorded by default.

See [command list](docs/COMMANDS.md) for the registered phrases and [verification](docs/FEATURE_VERIFICATION.md) for what has and has not been tested.

## Build a standalone installer on Windows

Install free NSIS and put `makensis.exe` on PATH. From a working environment:

```bat
scripts\build_release.bat
```

Expected *after successful build*: `release\NeuroEase_Setup_v1.0.0.exe` and `release\NeuroEase_Portable_v1.0.0.zip`. There is no executable in this source ZIP. Clean Windows installation, bundled model redistribution rights, Windows hardware performance, and all OS actions must be verified before public distribution. Code signing may cost money. See THIRD_PARTY_NOTICES.md.

## Project status

This is an updated source development build, not a certified assistive device, native OS, or validated production installer. The UI is Tkinter to preserve the working baseline. Multi-monitor support, Hindi recognition, full AI personalization/ANFIS, a tray interface, unrestricted file automation and full Windows release validation remain future work. Do not use the application as the only emergency input method.
