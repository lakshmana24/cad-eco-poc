import os
from datetime import datetime, timezone
from typing import Dict, Any

from cad_eco.models import RunState
from cad_eco.snapshot import perform_rollback
from cad_eco.audit import log_audit_event
from cad_eco.report import generate_pdf_report
from cad_eco.closeout import closeout_run

def submit_review_decision(
    run_state: RunState,
    decision: str,  # approve | reject
    reviewer_name: str,
    comment: str = "",
    confirm_errors: bool = False,
    db_path: str = "data/audit.db"
) -> RunState:
    if not reviewer_name:
        raise ValueError("Reviewer identity (name/ID) is required.")
        
    run_state.reviewer_name = reviewer_name
    run_state.reviewer_comment = comment
    run_state.review_timestamp = datetime.now(timezone.utc).isoformat()
    
    # Check for rebuild errors
    has_rebuild_errors = any("errors" in item.rebuild_status.lower() for item in run_state.impact_items)
    
    if decision.lower() == "approve":
        if has_rebuild_errors and not confirm_errors:
            raise ValueError("Cannot approve run with rebuild errors without explicit confirmation.")
            
        run_state.status = "APPROVED"
        log_audit_event(
            run_id=run_state.run_id,
            change_id=run_state.change_id,
            step_no=8,
            step_name="review",
            actor_type="human",
            actor_name=reviewer_name,
            action="approve_change",
            target=run_state.change_id,
            input_data={"decision": "approve", "comment": comment},
            output_data={"status": "APPROVED"},
            status="ok",
            details=f"Engineering change APPROVED by {reviewer_name}."
        )
        closeout_run(run_state, "APPROVED", reviewer_name, comment, db_path=db_path)
        
    elif decision.lower() == "reject":
        # Automatic Rollback
        rollback_success, restored_snaps = perform_rollback(run_state.snapshots)
        run_state.snapshots = restored_snaps
        
        final_status = "REJECTED_ROLLED_BACK" if rollback_success else "ROLLBACK_FAILED"
        run_state.status = final_status
        
        log_audit_event(
            run_id=run_state.run_id,
            change_id=run_state.change_id,
            step_no=8,
            step_name="review",
            actor_type="human",
            actor_name=reviewer_name,
            action="reject_change",
            target=run_state.change_id,
            input_data={"decision": "reject", "comment": comment},
            output_data={"status": final_status, "rollback_verified": rollback_success},
            status="warn" if rollback_success else "error",
            details=f"Engineering change REJECTED by {reviewer_name}. Rollback verified: {rollback_success}."
        )
        closeout_run(run_state, final_status, reviewer_name, comment, db_path=db_path)
        
    else:
        raise ValueError(f"Invalid decision '{decision}'. Must be 'approve' or 'reject'.")
        
    # Regenerate report with updated decision & rollback info
    generate_pdf_report(run_state, db_path=db_path)
    
    return run_state
