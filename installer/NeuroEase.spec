# -*- mode: python ; coding: utf-8 -*-
import os
from pathlib import Path
from PyInstaller.utils.hooks import collect_all

project = Path(SPECPATH).parent
models = Path(os.environ["NE_MODEL_DIR"])
datas = [
    (str(models / "face_landmarker.task"), "models"),
    (str(models / "hand_landmarker.task"), "models"),
    (str(models / "vosk-model-small-en-us-0.15"), "models/vosk-model-small-en-us-0.15"),
    (str(project / "README.md"), "docs"),
    (str(project / "THIRD_PARTY_NOTICES.md"), "docs"),
]
binaries = []
hidden = []
for package in ("mediapipe", "vosk", "_sounddevice_data", "comtypes"):
    data, native, imports = collect_all(package)
    datas.extend(data)
    binaries.extend(native)
    hidden.extend(imports)

analysis = Analysis(
    [str(project / "main.py")],
    pathex=[str(project)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hidden,
)
archive = PYZ(analysis.pure)
program = EXE(archive, analysis.scripts, [], exclude_binaries=True,
              name="NeuroEase", console=False)
bundle = COLLECT(program, analysis.binaries, analysis.datas, name="NeuroEase")
