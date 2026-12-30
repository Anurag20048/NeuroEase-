# Independent test report

Tested on Linux, Python 3.12.16. On the Jarvis baseline, 29 tests ran (27 passed, two skipped). For this revision:

- 47 total, 45 passed, 0 failed, 2 skipped.
- Python source compilation successful.
- Tests include synthetic landmark geometry passed through the production recognizer, mock Win32 action transitions, confidence-aware aliases and one-shot speech routing, clarification/confirmation timeout, and emergency latch.
- Native inference tests require MediaPipe/Vosk binaries, downloaded models and sample fixtures. They were skipped. The local dependency cache does not contain the MediaPipe wheel.
- GUI launch reached Tk initialization and exited with "NeuroEase needs a graphical desktop." This environment has no Windows desktop, camera or microphone.
- Windows setup/installer, actual speech recognition and native gesture/gaze accuracy remain unverified.
- See TEST_OUTPUT.txt for the full newly executed unittest output.

Six desktop tests cover hand dwell, relative palm motion and rearming, loss, pinch deduplication, disabling dwell and keyboard command routing. Pointer tests are simulated. Run TEST_DESKTOP.bat on Windows for actual event receipt.

## Manual Windows acceptance checklist

1. Run scripts/diagnose.bat. Verify both models and microphone device list.
2. Start camera in Preview mode, move your index finger and pinch. Check Pose labels before enabling controls.
3. Select Hand, enable controls; test pointing, left pinch, right pinch, release/rearm, scrolling, fist drag and open-palm release in an empty Notepad window.
4. Cover camera or disconnect it during drag: held input should release. Test Ctrl+Alt+Esc; verify no subsequent input until manual enable.
5. Calibrate Eye mode. Review validation RMS and independent worst error; reject unreliable calibration. Test dwell vs ordinary blinking.
6. In Auto/Combined, test losing one modality and conflicting voice/gesture click.
7. Start voice. Verify meter; test Hey Jarvis, open Notepad; use Listen once if wake phrase fails. Compare restricted/free-speech modes in quiet conditions.
8. Dictate into Notepad, change focus, verify dictation stops. Test Stop dictation, punctuation via commands, copy/paste, and save on a disposable document.
9. Test read this and read clipboard with harmless text. Verify TTS cannot trigger commands. Test stop speaking.
10. Test pause/resume; never test close window or lock during an unsaved session. Confirm expired or changed-window requests are rejected.
11. Build installer on Windows and verify clean install, offline operation and uninstall on a separate clean test machine/VM.
12. Record actual response latency, false clicks, speech command success and gaze validation error; do not declare release ready based on mock tests.
