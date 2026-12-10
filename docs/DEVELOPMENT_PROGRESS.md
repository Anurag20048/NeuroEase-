# NeuroEase development progress

This session extended the existing launcher, local settings, and command allowlist in place. The original seven regression tests remain in the suite.

| Area | Status | Evidence or pending verification |
|---|---|---|
| Python environment | PASS | Runtime and development dependencies installed in a dedicated CPython 3.11.18 Linux environment. pip check completed. All seven pinned direct Windows x64 wheels were retrieved for the CPython 3.11 target. Windows setup batch files are untested. |
| Shared capture and cleanup | PARTIAL | Integration test drives one camera abstraction with recorded frames through both native tasks and checks capture release. Physical camera and unplug handling require validation. |
| Calibration | PARTIAL | Five- and nine-target fits, identity-bound persistence, and rejection of degenerate input were tested. On-screen accuracy and Windows DPI behavior need hardware testing. |
| Gaze and gesture controls | PARTIAL | Real face and iris inference and 21-point hand inference passed on sample images. Dwell, pinch debouncing, drag release, and low-light and stale-frame gates were tested with a mock pointer. Windows cursor output is unverified. |
| Device and emergency controls | PARTIAL | Camera index, background microphone enumeration, Windows screen dimensions and DPI, Ctrl+Alt+Esc polling, and release on stop are implemented. Live audio requires a working PortAudio backend. Global stop requires Windows testing. |
| Offline voice | PARTIAL | Actual English Vosk model decoded a recorded WAV. Wake, timeout, confidence, command allowlist, and dictation routing have automated coverage. Live microphone, Windows text insertion, speech feedback, and voice commands need integration testing on Windows. |
| Fuzzy and combined input | PARTIAL | Sugeno rules adapt smoothing, dwell, pinch threshold, and gesture hold within bounds. Combined mode pairs gaze positioning with hand actions. Windows validation and broader context-aware decision rules are pending. |
| Windows automation | PARTIAL | Allowlisted app launch, mouse actions, keyboard shortcuts, and text insertion are wired to Windows APIs. UI Automation, file operations, and sensitive-action confirmation are pending. |
| Desktop UI | PARTIAL | Tkinter now exposes preview, calibration, voice, device selection, and measured camera statistics. PySide6 migration, tray, startup, and broader profiles and accessibility settings are pending. |
| Windows installer | NOT TESTED | PyInstaller and NSIS build scripts were added. No Windows setup executable was generated. Clean installation and redistribution review are pending. |

## Session verification

- CPython 3.11.18 on Linux. The complete suite ran **21 tests, with 21 passes and zero failures**.
- The real vision test uses official MediaPipe face and hand Tasks binaries with example images. It supplies recorded images through a mocked capture device to the production worker. It does not send Windows input.
- The recorded speech test uses native Vosk with the official lightweight English model and checks a recognized phrase and genuine word confidence.
- Initial vision testing exposed a failure when the test changed image sizes and scenes in consecutive frames. The revised test supplies equal-sized frames and allows video tracking time to reacquire the hand. It passes and does not establish reacquisition timing on physical hardware.
- Launching the GUI in this session reached the guarded display initialization and exited with the expected missing-display diagnostic. Linux lacks a usable display socket and a native PortAudio installation. Interactive UI and audio-device verification are pending.

## Reproduce the native integration tests

Run the model download script with `--speech`. Place the following upstream examples in a local directory under the stated filenames and set `NEUROEASE_TEST_IMAGES` to that directory before running the test script.

- [portrait.jpg](https://storage.googleapis.com/mediapipe-assets/portrait.jpg)
- [hand.jpg](https://storage.googleapis.com/mediapipe-assets/thumb_up.jpg)
- [speech.wav](https://raw.githubusercontent.com/alphacep/vosk-api/master/python/example/test.wav)

The default test command skips these two native inference tests when the environment variable is absent.

## Files in this update

- Modified `neuroease/app.py`, `neuroease/core.py`, `scripts/setup_environment.bat`, `README.md`, and this progress report.
- Added `neuroease/vision.py`, `vision_panel.py`, `interaction.py`, `fusion.py`, `model_assets.py`, `platform_io.py`, `voice.py`, and `voice_panel.py`.
- Added the runtime and development requirements, `scripts/download_models.py`, `scripts/build_release.bat`, and the NSIS installer sources under `installer/`.
- Added `tests/test_vision.py`, `tests/test_fusion.py`, `tests/test_voice.py`, and `THIRD_PARTY_NOTICES.md`.

## Decision and calibration update

The current update centralizes normal desktop actions, measures independent gaze validation error, adds fixed keyboard commands, and adds a PyInstaller spec and portable archive script. See PROJECT_AUDIT.md and FEATURE_VERIFICATION.md for findings and status.
