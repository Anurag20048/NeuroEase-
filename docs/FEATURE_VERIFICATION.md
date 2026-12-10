# Feature verification

This session inventory groups the requirements into 16 areas. The production criteria require additional implementation and Windows testing. The table is scoped to the areas audited in this update.

| ID | Function | Source | Expected behavior | Actual behavior | Evidence | Status | Remaining issue |
|---|---|---|---|---|---|---|---|
| 01 | Settings | core.py | Validate and persist | Atomic JSON settings | Core tests | PASS | |
| 02 | Decision gate | decision.py | Reject paused and stale actions; resolve conflicts | Shared gate, voice priority, duplicate click checks | Decision tests | PASS | |
| 03 | Calibration math | interaction.py | Fit and score independent targets | Pixel RMS and maximum | Calibration tests | PASS | |
| 04 | Shared native inference | vision.py | Produce face, iris and hand observations | Real models run on fixture input | Native vision test | PASS | |
| 05 | Offline speech decoding | voice.py | Recognize recorded local audio | Native model decodes WAV | Native Vosk test | PASS | |
| 06 | Gaze workflow | vision_panel.py | Calibrate and move cursor | Calibration and control wired | Mock output tests | PARTIAL | Head compensation, multi-monitor and live accuracy |
| 07 | Gestures | interaction.py | Recognize requested controls | Existing pinch, drag and scroll | Mock tests | PARTIAL | Two-hand actions, gesture training and classification confidence |
| 08 | Voice workflows | voice_panel.py | Control apps and dictate | Fixed commands and new keyboard shortcuts | Parser and recorded audio | PARTIAL | Live Windows workflow and full command set |
| 09 | Multimodal intelligence | decision.py, fusion.py | Resolve and adapt to inputs | Arbitration and existing visual tuning | Decision and fusion tests | PARTIAL | Risk, application context and confirmation rules |
| 10 | Device recovery | vision.py, voice.py | Restore devices after disconnect | Worker status and stop handling | Code audit | PARTIAL | Recovery and native read cancellation |
| 11 | Desktop UI | app.py | Functional accessible interface | Tkinter source and guarded startup | Launch probe | PARTIAL | PySide6, tray and interactive verification |
| 12 | Head control | | Move cursor with head | Absent | Source audit | NOT IMPLEMENTED | |
| 13 | Profiles | | Persist and switch user profiles | Absent | Source audit | NOT IMPLEMENTED | |
| 14 | Sensitive operations | | Confirm destructive actions | Absent | Source audit | NOT IMPLEMENTED | |
| 15 | Windows installation | installer/ | Build and clean install | Build scripts and spec | Linux source review | BLOCKED | Native Windows build and install environment |
| 16 | Windows hardware | platform_io.py | Verify live I/O and global stop | Native verification pending | No Windows hardware in executor | BLOCKED | Webcam, mic, speaker, DPI and hotkey |

For this grouped inventory, 11 of 16 areas have at least partial implementation (68.75%) and 5 of 16 meet the scoped verification criteria (31.25%). Counts are 5 PASS, 6 PARTIAL, 3 NOT IMPLEMENTED, 2 BLOCKED, 0 FAIL and 0 NOT TESTED. These are audit-area counts, independent of individual tests or production completion.
