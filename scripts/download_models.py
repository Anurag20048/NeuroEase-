"""Download and verify the pinned offline models."""
import argparse
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from neuroease.model_assets import (
    SPEECH_DIGEST, SPEECH_MODEL, VISION_MODELS, model_directory, verify_file,
)


def download(url, path, checksum):
    with urlopen(url, timeout=30) as response, path.open("wb") as output:
        shutil.copyfileobj(response, output)
    verify_file(path, checksum)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--destination", type=Path, default=model_directory())
    parser.add_argument("--speech", action="store_true", help="Also obtain the offline English Vosk model.")
    args = parser.parse_args()
    destination = args.destination
    destination.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination) as scratch:
        temporary = Path(scratch)
        for name, digest in VISION_MODELS.items():
            filename = f"{name}.task"
            target = temporary / filename
            url = f"https://storage.googleapis.com/mediapipe-models/{name}/{name}/float16/1/{filename}"
            try:
                verify_file(destination / filename,digest)
            except (OSError,ValueError):
                download(url, target, digest)
                target.replace(destination / filename)
            print(destination / filename)
        if args.speech:
            installed = destination / SPEECH_MODEL
            if installed.exists() and not (installed/"am"/"final.mdl").is_file():
                raise ValueError(f"Speech model incomplete: rename {installed} and run this script again.")
            if not installed.exists():
                archive = temporary / f"{SPEECH_MODEL}.zip"
                download(f"https://alphacephei.com/vosk/models/{archive.name}", archive, SPEECH_DIGEST)
                with ZipFile(archive) as bundle:
                    bundle.extractall(temporary)
                (temporary / SPEECH_MODEL).replace(installed)
            print(installed)


if __name__ == "__main__":
    main()
