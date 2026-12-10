# Test report

The updated source ran on CPython 3.11.18 in a dedicated Linux environment. Dependency resolution and compilation succeeded.

| Check | Result |
|---|---|
| Baseline suite | 19 passed, 2 skipped |
| Updated default suite | 24 passed, 2 skipped |
| Updated suite with models and fixtures | 26 passed, 0 failed, 0 skipped |
| GUI entry point | Reached the missing graphical desktop guard |
| Windows installation and hardware | Not tested |

Native inference used the pinned downloaded MediaPipe face and hand models, the pinned English Vosk model, real example images and a WAV file. Automated safety checks used a mocked pointer backend. These tests do not provide live gaze accuracy, live microphone latency or hardware performance measurements.
