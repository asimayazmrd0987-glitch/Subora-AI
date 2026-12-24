import os, sys, traceback, ctypes, runpy
from pathlib import Path

base = Path(__file__).resolve().parent
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w")
try:
    runpy.run_path(str(base / "main.py"), run_name="__main__")
except Exception:
    detail = traceback.format_exc()
    print(detail, file=sys.stderr)
    if sys.platform == "win32":
        ctypes.windll.user32.MessageBoxW(
            None, detail[-1800:], "Subora startup error", 16
        )
    else:
        raise
