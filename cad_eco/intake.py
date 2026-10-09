import os
import json
from cad_eco.models import ECOInput

def read_eco(eco_id: str, plm_dir: str = "data/plm") -> ECOInput:
    filename = f"{eco_id}.json" if not eco_id.endswith(".json") else eco_id
    filepath = os.path.join(plm_dir, filename)
    
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"ECO file not found: {filepath}")
        
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)
        
    return ECOInput(**data)
