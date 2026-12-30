"""Archive the built Windows bundle and write SHA-256 checksums."""
import hashlib
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


def main():
    root = Path(__file__).resolve().parents[1]
    distribution = root / "dist" / "NeuroEase"
    release = root / "release"
    installer = release / "NeuroEase_Setup_v1.0.0.exe"
    portable = release / "NeuroEase_Portable_v1.0.0.zip"
    for required in (distribution / "NeuroEase.exe", installer):
        with required.open("rb") as binary:
            if binary.read(2) != b"MZ":
                raise ValueError(f"Expected a Windows executable: {required}")
    with ZipFile(portable, "w", ZIP_DEFLATED) as archive:
        for path in sorted(distribution.rglob("*")):
            if path.is_file():
                archive.write(path, Path("NeuroEase") / path.relative_to(distribution))
    checksums = []
    for path in (installer, portable):
        with path.open("rb") as data:
            digest=hashlib.sha256()
            for block in iter(lambda:data.read(1024*1024),b""):
                digest.update(block)
            checksums.append(f"{digest.hexdigest()}  {path.name}")
    (release / "SHA256SUMS.txt").write_text("\n".join(checksums) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
