import subprocess
import os
import sys
from dotenv import load_dotenv

load_dotenv()

def get_freecad_cmd():
    freecad_env = os.getenv("FREECAD_CMD")
    if freecad_env and os.path.exists(freecad_env):
        return freecad_env
    candidates = [
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\FreeCAD 1.1\bin\freecadcmd.exe"),
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\FreeCAD 1.0\bin\freecadcmd.exe"),
        r"C:\Program Files\FreeCAD 1.1\bin\freecadcmd.exe",
        r"C:\Program Files\FreeCAD 1.0\bin\freecadcmd.exe",
        r"C:\Program Files\FreeCAD\bin\freecadcmd.exe",
    ]
    for cand in candidates:
        if os.path.exists(cand):
            return cand
    import shutil
    w = shutil.which("freecadcmd") or shutil.which("FreeCADCmd")
    if w:
        return w
    return freecad_env or candidates[0]

def reset_samples():
    freecad_cmd = get_freecad_cmd()
    script = os.path.abspath(os.path.join(os.path.dirname(__file__), "generate_samples.py"))
    
    print(f"Resetting sample dataset using FreeCADCmd at {freecad_cmd}...")
    res = subprocess.run(
        [freecad_cmd, "-c", f"exec(open(r'{script}').read())"],
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        timeout=60
    )
    if res.returncode == 0:
        print("Sample dataset successfully reset to pristine state!")
    else:
        print(f"Failed to reset dataset: {res.stderr}")
        sys.exit(1)

if __name__ == "__main__":
    reset_samples()
