import os
import sqlite3
import json
from datetime import datetime, timezone

from cad_eco.models import RunState
from cad_eco.audit import DB_PATH, init_audit_db, log_audit_event

def closeout_run(
    run_state: RunState,
    final_status: str,
    actor_name: str,
    comment: str = "",
    db_path: str = DB_PATH,
    output_dir: str = "output/runs"
) -> RunState:
    run_state.status = final_status
    if comment:
        run_state.reviewer_comment = comment
        
    init_audit_db(db_path)
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    timestamp_utc = datetime.now(timezone.utc).isoformat()
    
    # Write to eco_status mock PLM table
    cursor.execute("""
    INSERT OR REPLACE INTO eco_status (change_id, run_id, status, updated_by, timestamp_utc, comment)
    VALUES (?, ?, ?, ?, ?, ?)
    """, (run_state.change_id, run_state.run_id, final_status, actor_name, timestamp_utc, comment))
    
    conn.commit()
    conn.close()
    
    # Save finalized run.json
    run_dir = os.path.join(output_dir, run_state.run_id)
    os.makedirs(run_dir, exist_ok=True)
    run_json_path = os.path.join(run_dir, "run.json")
    
    with open(run_json_path, "w", encoding="utf-8") as f:
        f.write(run_state.model_dump_json(indent=2))
        
    log_audit_event(
        run_id=run_state.run_id,
        change_id=run_state.change_id,
        step_no=9,
        step_name="closeout",
        actor_type="system",
        actor_name=actor_name,
        action="closeout_run",
        target=run_state.change_id,
        input_data={"status": final_status, "comment": comment},
        output_data={"run_json_path": run_json_path},
        status="ok" if "FAILED" not in final_status else "error",
        details=f"Run closed with final status {final_status} by {actor_name}."
    )
    
    return run_state
