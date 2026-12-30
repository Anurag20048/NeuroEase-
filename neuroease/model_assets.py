"""Coordinates for the exact offline model releases used by NeuroEase."""
import hashlib
from pathlib import Path
import sys

from neuroease.core import data_directory

VISION_MODELS = {
    "face_landmarker": "64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff",
    "hand_landmarker": "fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1",
}
SPEECH_MODEL = "vosk-model-small-en-us-0.15"
SPEECH_DIGEST = "30f26242c4eb449f948e42cb302dd7a686cb29a3423a8367f99ff41780942498"


def model_directory():
    bundled = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)) / "models"
    return bundled if getattr(sys, "frozen", False) and bundled.is_dir() else data_directory() / "models"


def verify_file(path, digest):
    with path.open("rb") as source:
        hasher=hashlib.sha256()
        for block in iter(lambda:source.read(1024*1024),b""):
            hasher.update(block)
        if hasher.hexdigest() != digest:
            raise ValueError(f"Model checksum does not match: {path.name}")
