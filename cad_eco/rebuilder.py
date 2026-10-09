import os
from typing import List
from cad_eco.models import ImpactItem
from cad_eco.adapters.base import CADAdapter

def rebuild_downstream(
    impact_items: List[ImpactItem],
    adapter: CADAdapter,
    cad_dir: str = "data/cad"
) -> List[ImpactItem]:
    # Group A items are auto-rebuild. Group B are flagged.
    for item in impact_items:
        if "Group A" in item.classification:
            file_path = os.path.join(cad_dir, item.file)
            if not os.path.exists(file_path):
                item.rebuild_status = "Rebuilt with errors"
                item.notes += f" | Error: File not found at {file_path}"
                continue
                
            try:
                res = adapter.rebuild(file_path)
                if res.get("recompute_ok"):
                    item.rebuild_status = "Rebuilt OK"
                    item.notes += " | Recompute verified clean (0 errors)."
                else:
                    item.rebuild_status = "Rebuilt with errors"
                    errs = ", ".join(res.get("errors", []))
                    item.notes += f" | Recompute errors: {errs}"
            except Exception as e:
                item.rebuild_status = "Rebuilt with errors"
                item.notes += f" | Exception during rebuild: {e}"
        elif "Group B" in item.classification:
            item.rebuild_status = "Flagged"
            
    return impact_items
