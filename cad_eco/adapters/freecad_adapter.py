import os
import json
import tempfile
import subprocess
import shutil
from typing import Dict, Any, List
from dotenv import load_dotenv

from cad_eco.adapters.base import CADAdapter

load_dotenv()

def resolve_freecad_cmd(freecad_cmd: str = None) -> str:
    if freecad_cmd and os.path.exists(freecad_cmd):
        return freecad_cmd
    env_cmd = os.getenv("FREECAD_CMD")
    if env_cmd and os.path.exists(env_cmd):
        return env_cmd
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
    which_cmd = shutil.which("freecadcmd") or shutil.which("FreeCADCmd")
    if which_cmd:
        return which_cmd
    return env_cmd or freecad_cmd or candidates[0]

class FreeCADAdapter(CADAdapter):
    def __init__(self, freecad_cmd: str = None, timeout_seconds: int = 60):
        self.freecad_cmd = resolve_freecad_cmd(freecad_cmd)
        self.timeout_seconds = timeout_seconds
        self.worker_script = os.path.abspath(os.path.join(os.path.dirname(__file__), "freecad_worker.py"))

    def _run_worker(self, action: str, params: Dict[str, Any]) -> Dict[str, Any]:
        payload = {"action": action, **params}
        
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
            json.dump(payload, f)
            payload_path = f.name

        try:
            # Build command: FreeCADCmd -c "exec(open(r'worker_path').read())" payload_path
            # In FreeCADCmd -c, sys.argv[0] is the command string, sys.argv[1] is payload_path
            cmd_py = (
                f"import sys; sys.argv=['worker', r'{payload_path}']; "
                f"exec(open(r'{self.worker_script}').read())"
            )
            cmd = [self.freecad_cmd, "-c", cmd_py]
            
            res = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                stdin=subprocess.DEVNULL,
                timeout=self.timeout_seconds
            )
            
            stdout = res.stdout
            if "WORKER_RESULT_START" in stdout and "WORKER_RESULT_END" in stdout:
                json_str = stdout.split("WORKER_RESULT_START")[1].split("WORKER_RESULT_END")[0].strip()
                result = json.loads(json_str)
                if "error" in result:
                    raise RuntimeError(f"FreeCAD Worker error: {result['error']}")
                return result
            else:
                stderr = res.stderr
                raise RuntimeError(f"FreeCAD subprocess failed (code {res.returncode}): {stdout}\n{stderr}")
        finally:
            if os.path.exists(payload_path):
                try:
                    os.remove(payload_path)
                except Exception:
                    pass

    def read_parameter(self, file_path: str, parameter_name: str) -> float:
        res = self._run_worker("read_parameter", {"file_path": os.path.abspath(file_path), "parameter_name": parameter_name})
        return float(res["value"])

    def set_parameter(self, file_path: str, parameter_name: str, value: float) -> Dict[str, Any]:
        return self._run_worker("set_parameter", {
            "file_path": os.path.abspath(file_path),
            "parameter_name": parameter_name,
            "value": value
        })

    def rebuild(self, file_path: str) -> Dict[str, Any]:
        return self._run_worker("rebuild", {"file_path": os.path.abspath(file_path)})

    def get_references(self, file_path: str) -> List[str]:
        res = self._run_worker("get_references", {"file_path": os.path.abspath(file_path)})
        return res.get("references", [])

    def export_preview(self, file_path: str, out_png_path: str) -> str:
        res = self._run_worker("export_preview", {
            "file_path": os.path.abspath(file_path),
            "out_png_path": os.path.abspath(out_png_path)
        })
        return res["out_png_path"]
