# NeuroEase source audit

The supplied Development Update archive contained 28 files. Python compilation succeeded. The baseline suite ran 21 tests with 19 passes and two skips for missing sample fixtures. Source inspection found 16 registered voice commands, MediaPipe Tasks and Vosk integration, a Tkinter UI, and Windows packaging scripts. The archive contained no executable, portable binary bundle, or installer.

| Finding | Change |
|---|---|
| Voice and visual actions called Windows independently, so a voice shortcut and gaze or gesture could act on different UI targets in the same tick. | A central decision manager checks the existing gate immediately before incoming actions and grants accepted voice actions short priority. Cross-source clicks share a cooldown. Stop and button release stay available during pause. |
| Gaze fitting RMS was presented as the only calibration measure. | Collect four additional targets outside the fit and display RMS and worst error in pixels. |
| The dictation router lowercased recognition payloads. | Preserve recognizer casing in dictation while normalizing only command matching. |
| The command table lacked common keyboard and browser navigation. | Added fixed key combinations for editing, saving and navigation. The app allowlist still controls launches. |
| Windows build logic lacked a dedicated PyInstaller spec and portable archive output. | Added one-directory spec and portable packaging with hashes, pending Windows verification. |
| Duplicate starts, native reads that block, GUI-thread hotkey polling, and device recovery still need lifecycle work. | Existing bounded queues and cleanup retained. Native stop latency and device recovery remain unverified. |
| Handedness confidence is used as a tracking gate in the baseline. | Gesture-specific confidence still needs implementation. |
| The full binary model redistribution inventory and approvals remain incomplete. | Source archive excludes model binaries. Existing license notes remain applicable. |
