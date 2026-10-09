import os
import yaml
from typing import List, Dict, Any

from cad_eco.models import StepTimer

def calculate_manual_estimates(
    impact_file_count: int,
    yaml_path: str = "config/manual_baseline.yaml"
) -> Dict[str, float]:
    if not os.path.exists(yaml_path):
        return {}
        
    with open(yaml_path, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
        
    steps = cfg.get("steps", {})
    estimates = {}
    
    estimates["intake"] = float(steps.get("intake", {}).get("manual_minutes", 15.0))
    estimates["interpretation"] = float(steps.get("interpretation", {}).get("manual_minutes", 25.0))
    estimates["locator"] = float(steps.get("locator", {}).get("manual_minutes", 10.0))
    estimates["apply_change"] = float(steps.get("apply_change", {}).get("manual_minutes", 20.0))
    estimates["dependency_analysis"] = float(steps.get("dependency_analysis", {}).get("manual_minutes", 45.0))
    
    per_file = float(steps.get("rebuild_downstream", {}).get("manual_minutes_per_file", 20.0))
    estimates["rebuild_downstream"] = per_file * max(1, impact_file_count)
    
    estimates["generate_report"] = float(steps.get("generate_report", {}).get("manual_minutes", 30.0))
    estimates["review"] = float(steps.get("review", {}).get("manual_minutes", 15.0))
    estimates["closeout"] = float(steps.get("closeout", {}).get("manual_minutes", 10.0))
    
    return estimates

def generate_time_comparison_summary(
    timing_records: List[StepTimer]
) -> Dict[str, Any]:
    total_auto_sec = sum(t.duration_seconds for t in timing_records)
    total_auto_min = total_auto_sec / 60.0
    
    total_manual_min = sum(t.manual_estimate_minutes for t in timing_records)
    
    time_saved_min = max(0.0, total_manual_min - total_auto_min)
    pct_reduction = (time_saved_min / total_manual_min * 100.0) if total_manual_min > 0 else 0.0
    
    return {
        "manual_total_minutes": round(total_manual_min, 2),
        "automated_total_seconds": round(total_auto_sec, 2),
        "automated_total_minutes": round(total_auto_min, 2),
        "time_saved_minutes": round(time_saved_min, 2),
        "percentage_reduction": round(pct_reduction, 1),
        "disclaimer": "Manual engineering figures are labelled as estimates — to be replaced with measured baseline."
    }
