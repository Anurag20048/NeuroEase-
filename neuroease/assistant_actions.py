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
        "settings": ("ms-settings:", "Opening Windows Settings."),
        "browser": ("https://www.google.com/", "Opening your browser."),
    }
    if action == "study":
        if not launch("Open Notepad"):
            return "I couldn't start study mode. Try again in a moment."
        os.startfile("shell:Personal")
        return "Study mode requested. Opening Notepad and Documents."
    target, message = destinations[action]
    os.startfile(target)
    return message
