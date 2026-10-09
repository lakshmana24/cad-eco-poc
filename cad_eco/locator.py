import os
import json

def locate_part(part_id: str, metadata_path: str = "data/metadata.json", cad_dir: str = "data/cad") -> str:
    if not os.path.exists(metadata_path):
        raise FileNotFoundError(f"Metadata file not found: {metadata_path}")
        
    with open(metadata_path, "r", encoding="utf-8") as f:
        meta = json.load(f)
        
    part_entry = None
    for p in meta.get("parts", []):
        if p["id"].lower() == part_id.lower() or part_id.lower() in [a.lower() for a in p.get("aliases", [])]:
            part_entry = p
            break
            
    if not part_entry:
        raise ValueError(f"Part '{part_id}' not found in metadata index.")
        
    filename = part_entry["file"]
    filepath = os.path.join(cad_dir, filename)
    
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"CAD file for part '{part_id}' not found at: {filepath}")
        
    return filepath
