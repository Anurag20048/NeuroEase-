# Source audit

Reviewed the saved development update and the more recent Jarvis update; the latter was used as the baseline. Prior problems: fixed word lookup and minimum confidence including the wake phrase; no acknowledgement of rejected speech; unrestricted decoding for command recognition; weak pose classification, handedness as gesture confidence, pose transitions causing repeated clicks, no fallback when eye target is lost in Combined mode; TTS filtering only dictation, and no independent GUI heartbeat stop. The revision addresses these specific code paths.

No actual failure recording or webcam sample from the user's current laptop was supplied, so these are source findings and tested fixes, not a proven root cause of every live recognition issue.
