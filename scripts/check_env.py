import os
import sys
import platform
import subprocess
import json
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

def check_env():
    results = {
        "os": platform.system() + " " + platform.release(),
        "python_version": sys.version.split()[0],
        "freecad_cmd": None,
        "freecad_version": None,
        "python_deps": {},
        "groq_status": "Not checked"
    }

    # 1. Locate FreeCADCmd
    freecad_env = os.getenv("FREECAD_CMD")
    candidates = []
    if freecad_env:
        candidates.append(freecad_env)
    
    # Standard locations on Windows
    candidates.extend([
        r"C:\Program Files\FreeCAD 1.1\bin\freecadcmd.exe",
        r"C:\Program Files\FreeCAD 1.0\bin\freecadcmd.exe",
        r"C:\Program Files\FreeCAD\bin\freecadcmd.exe",
        "FreeCADCmd"
    ])

    for cand in candidates:
        try:
            res = subprocess.run([cand, "--version"], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=5)
            if res.returncode == 0:
                results["freecad_cmd"] = cand
                results["freecad_version"] = res.stdout.strip()
                break
        except Exception:
            continue

    # 2. Check Python packages
    packages = ["groq", "pydantic", "streamlit", "jinja2", "networkx", "matplotlib", "pytest", "dotenv", "yaml"]
    for pkg in packages:
        try:
            if pkg == "dotenv":
                import dotenv
            elif pkg == "yaml":
                import yaml
            else:
                __import__(pkg)
            results["python_deps"][pkg] = "OK"
        except ImportError as e:
            results["python_deps"][pkg] = f"MISSING ({e})"

    # 3. Check Groq API
    groq_api_key = os.getenv("GROQ_API_KEY")
    groq_model = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
    if not groq_api_key or groq_api_key == "your_groq_api_key_here":
        results["groq_status"] = "MISSING_KEY: GROQ_API_KEY is not set in .env or environment."
    else:
        try:
            from groq import Groq
            client = Groq(api_key=groq_api_key)
            completion = client.chat.completions.create(
                model=groq_model,
                messages=[{"role": "user", "content": "Respond with JSON: {\"status\": \"ok\"}"}],
                response_format={"type": "json_object"}
            )
            resp_content = completion.choices[0].message.content
            results["groq_status"] = f"SUCCESS: Model '{groq_model}' returned: {resp_content}"
        except Exception as e:
            results["groq_status"] = f"ERROR: {str(e)}"

    print(json.dumps(results, indent=2))
    return results

if __name__ == "__main__":
    check_env()
