"""Allowlisted local assistant actions and their spoken responses."""
from datetime import datetime
import os

ASSISTANT_COMMANDS = {
    "what time is it": "time",
    "tell me the time": "time",
    "what is today's date": "date",
    "battery status": "battery",
    "check battery": "battery",
    "open downloads": "downloads",
    "open documents": "documents",
    "open settings": "settings",
    "open browser": "browser",
    "open chrome": "chrome",
    "open edge": "edge",
    "open visual studio code": "vscode",
    "open vs code": "vscode",
    "open word": "word",
    "open excel": "excel",
    "open powerpoint": "powerpoint",
    "open task manager": "taskmgr",
    "open desktop": "desktop",
    "start study mode": "study",
    "what can you do": "help",
}


def run_action(action, launch, battery, now=datetime.now):
    if action == "time":
        return now().strftime("It is %I:%M %p.")
    if action == "date":
        return now().strftime("Today is %A, %d %B %Y.")
    if action == "battery":
        percentage, plugged_in = battery()
        if percentage is None:
            return "Battery level is unavailable."
        connection = {True: " Plugged in.", False: " Running on battery."}.get(plugged_in, "")
        return f"Battery is at {percentage} percent.{connection}"
    if action == "help":
        return "Try open downloads, open settings, start study mode, or check battery."
    destinations = {
        "downloads": ("shell:Downloads", "Opening Downloads."),
        "documents": ("shell:Personal", "Opening Documents."),
        "desktop": ("shell:Desktop", "Opening Desktop."),
        "settings": ("ms-settings:", "Opening Windows Settings."),
        "browser": ("https://www.google.com/", "Opening your browser."),
    }
    if action == "study":
        if not launch("Open Notepad"):
            return "I couldn't start study mode. Try again in a moment."
        os.startfile("shell:Personal")
        return "Study mode requested. Opening Notepad and Documents."
    if action in APPROVED_APPS:
        launch_approved(action)
        return f"Opening {APPROVED_APPS[action][1]}."
    target, message = destinations[action]
    os.startfile(target)
    return message

APPROVED_APPS = {
    "chrome": ("chrome.exe","Chrome"),
    "edge": ("msedge.exe","Edge"),
    "vscode": ("Code.exe","Visual Studio Code"),
    "word": ("WINWORD.EXE","Word"),
    "excel": ("EXCEL.EXE","Excel"),
    "powerpoint": ("POWERPNT.EXE","PowerPoint"),
    "taskmgr": ("Taskmgr.exe","Task Manager"),
}
def launch_approved(action):
    """Resolve only fixed executable names in Windows App Paths or known directories."""
    import sys
    from pathlib import Path
    import subprocess
    if sys.platform!="win32" or action not in APPROVED_APPS:
        raise OSError("That application is unavailable.")
    import winreg
    executable,_=APPROVED_APPS[action]
    candidates=[]
    key=r"Software\Microsoft\Windows\CurrentVersion\App Paths"+chr(92)+executable
    for root in (winreg.HKEY_CURRENT_USER,winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(root,key) as entry:
                value,_=winreg.QueryValueEx(entry,None)
                candidates.append(Path(os.path.expandvars(value.strip('"'))))
        except OSError:
            pass
    sysroot=Path(os.environ.get("SystemRoot",r"C:\Windows"))
    if action=="taskmgr":
        candidates.append(sysroot/"System32"/executable)
    relatives={"chrome":("Google/Chrome/Application/chrome.exe",),
               "edge":("Microsoft/Edge/Application/msedge.exe",),
               "vscode":("Microsoft VS Code/Code.exe","Programs/Microsoft VS Code/Code.exe"),
               "word":("Microsoft Office/root/Office16/WINWORD.EXE",),
               "excel":("Microsoft Office/root/Office16/EXCEL.EXE",),
               "powerpoint":("Microsoft Office/root/Office16/POWERPNT.EXE",)}
    for env in ("ProgramFiles","ProgramFiles(x86)","LOCALAPPDATA"):
        if env in os.environ:
            candidates.extend(Path(os.environ[env])/rel for rel in relatives.get(action,()))
    for candidate in candidates:
        if candidate.is_absolute() and candidate.name.casefold()==executable.casefold() and candidate.is_file():
            subprocess.Popen([str(candidate)],shell=False,cwd=candidate.parent)
            return
    raise OSError(f"{APPROVED_APPS[action][1]} is not installed or could not be located.")
