"""Local environment diagnostics, no camera/microphone content is captured."""
import importlib
from pathlib import Path
import platform
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from neuroease.model_assets import model_directory, VISION_MODELS, SPEECH_MODEL, verify_file

def main():
    print("Python:",sys.version)
    print("OS:",platform.platform())
    failures=0
    for name in ("tkinter","numpy","cv2","mediapipe.tasks.python.vision","sounddevice","vosk","PIL"):
        try:
            importlib.import_module(name)
            print(name,"OK")
        except Exception as e:
            print(name,"FAIL:",e)
            failures+=1
    for name,digest in VISION_MODELS.items():
        path=model_directory()/(name+".task")
        try:
            verify_file(path,digest)
            print(path.name,"OK")
        except (OSError,ValueError) as e:
            print(path.name,"FAIL:",e)
            failures+=1
    speech=model_directory()/SPEECH_MODEL
    for relative in ("am/final.mdl","conf/model.conf","graph/HCLr.fst","graph/Gr.fst"):
        if not (speech/relative).is_file():
            print("Missing Vosk file:",relative)
            failures+=1
    try:
        from neuroease.platform_io import microphones
        print("Microphones:",microphones())
    except Exception as e:
        print("Audio device discovery failed:",e)
        failures+=1
    print("Diagnostic failures:",failures)
    return int(bool(failures))
if __name__=="__main__":
    raise SystemExit(main())
