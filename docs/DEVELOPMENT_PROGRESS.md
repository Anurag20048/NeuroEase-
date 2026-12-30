# Recognition reliability update

## Implemented in this revision

- Preserved latest Jarvis baseline and earlier centralized decision manager.
- Replaced wrist-distance-only gesture rules with joint-angle and palm-scale geometry; removed incorrect handedness threshold as a gesture quality gate.
- Added preview landmark overlay, live pose label, pinch sensitivity, optional dwell, gaze/hand fallback, release/debounce, recognition timing and action reasons.
- Added restricted English Vosk grammar, free-speech alternative, explicit command aliases, one-shot listener, microphone meter and partial command diagnostic, separated wake and command confidence, and guarded dictation.
- Added explicit text read-out via focused Windows UI Automation or read-only clipboard, TTS suppression and stop button.
- Expanded fixed application/keyboard/mouse commands. Close window/lock confirmation is one-use, target-bound and expires.
- Added visual quality in decision arbitration, watchdog latch and safe rearming, checked native mouse input and updated dependency/model diagnostics.
- Added root launcher, Python 3.10 compatibility changes, installation instructions, command list and regression tests.

See TEST_REPORT.md for freshly executed tests and FEATURE_VERIFICATION.md for remaining blockers.
