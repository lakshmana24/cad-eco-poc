import os
import time
import json
import uuid
from typing import Optional, Dict, Any
from dotenv import load_dotenv

load_dotenv()

from cad_eco.models import RunState, StepTimer
from cad_eco.intake import read_eco
from cad_eco.interpreter import parse_eco_with_llm, validate_instruction
from cad_eco.locator import locate_part
from cad_eco.adapters.freecad_adapter import FreeCADAdapter
from cad_eco.dependency_engine import analyze_impact, build_dependency_graph
from cad_eco.rebuilder import rebuild_downstream
from cad_eco.snapshot import create_backup_snapshots, update_post_change_hashes, perform_rollback
from cad_eco.timing import calculate_manual_estimates
from cad_eco.graph_render import render_dependency_graph
from cad_eco.report import generate_pdf_report
from cad_eco.audit import log_audit_event, init_audit_db
from cad_eco.closeout import closeout_run

def execute_pipeline(
    eco_id: str,
    operator_name: str,
    db_path: str = "data/audit.db",
    plm_dir: str = "data/plm",
    metadata_path: str = "data/metadata.json",
    cad_dir: str = "data/cad",
    output_dir: str = "output/runs"
) -> RunState:
    run_id = f"RUN-{uuid.uuid4().hex[:8].upper()}"
    init_audit_db(db_path)
    
    with open(metadata_path, "r", encoding="utf-8") as f:
        metadata = json.load(f)
        
    adapter = FreeCADAdapter()
    manual_estimates = calculate_manual_estimates(6)
    
    # Step 1: Intake
    t0 = time.monotonic()
    eco = read_eco(eco_id, plm_dir)
    dt1 = time.monotonic() - t0
    
    run_state = RunState(
        run_id=run_id,
        change_id=eco.change_id,
        operator_name=operator_name,
        eco=eco,
        status="IN_PROGRESS"
    )
    
    run_state.timing_records.append(StepTimer(
        step_no=1, step_name="intake", duration_seconds=dt1,
        manual_estimate_minutes=manual_estimates.get("intake", 15.0)
    ))
    
    log_audit_event(
        run_id=run_id, change_id=eco.change_id, step_no=1, step_name="intake",
        actor_type="system", actor_name=operator_name, action="intake_eco",
        target=eco.change_id, input_data={"eco_id": eco_id}, output_data=eco.model_dump(),
        status="ok", details=f"ECO {eco.change_id} ingested.", db_path=db_path
    )
    
    # Step 2: Interpreter
    t0 = time.monotonic()
    try:
        instruction, llm_model, prompt_hash, raw_llm = parse_eco_with_llm(eco, metadata)
        validation = validate_instruction(instruction, eco, metadata, adapter, cad_dir)
        run_state.instruction = instruction
        run_state.validation = validation
        
        log_audit_event(
            run_id=run_id, change_id=eco.change_id, step_no=2, step_name="interpreter",
            actor_type="llm", actor_name=llm_model, action="interpret_eco",
            target=instruction.part if instruction else "UNKNOWN",
            input_data={"prompt_hash": prompt_hash, "description": eco.description},
            output_data={"raw_llm": raw_llm, "is_valid": validation.is_valid, "errors": validation.errors},
            status="ok" if validation.is_valid else "warn",
            details=f"LLM parsed instruction. Valid: {validation.is_valid}.", db_path=db_path
        )
        
        dt2 = time.monotonic() - t0
        run_state.timing_records.append(StepTimer(
            step_no=2, step_name="interpretation", duration_seconds=dt2,
            manual_estimate_minutes=manual_estimates.get("interpretation", 25.0)
        ))
        
        if not validation.is_valid:
            run_state.status = "FAILED"
            run_state.error_message = f"Interpretation Validation Failed: {', '.join(validation.errors)}"
            closeout_run(run_state, "FAILED", "system", run_state.error_message, db_path=db_path)
            return run_state
    except Exception as e:
        dt2 = time.monotonic() - t0
        run_state.timing_records.append(StepTimer(
            step_no=2, step_name="interpretation", duration_seconds=dt2,
            manual_estimate_minutes=manual_estimates.get("interpretation", 25.0)
        ))
        run_state.status = "FAILED"
        run_state.error_message = f"LLM Interpretation Exception: {e}"
        closeout_run(run_state, "FAILED", "system", run_state.error_message, db_path=db_path)
        return run_state

    # Step 3: Locator
    t0 = time.monotonic()
    try:
        target_cad_path = locate_part(run_state.instruction.part, metadata_path, cad_dir)
        run_state.target_cad_path = target_cad_path
        dt3 = time.monotonic() - t0
        run_state.timing_records.append(StepTimer(
            step_no=3, step_name="locator", duration_seconds=dt3,
            manual_estimate_minutes=manual_estimates.get("locator", 10.0)
        ))
        log_audit_event(
            run_id=run_id, change_id=eco.change_id, step_no=3, step_name="locator",
            actor_type="system", actor_name="locator_module", action="locate_cad_file",
            target=target_cad_path, input_data={"part": run_state.instruction.part},
            output_data={"file": target_cad_path}, status="ok", details=f"Target file located at {target_cad_path}.",
            db_path=db_path
        )
    except Exception as e:
        run_state.status = "FAILED"
        run_state.error_message = f"Part Locator Failed: {e}"
        closeout_run(run_state, "FAILED", "system", run_state.error_message, db_path=db_path)
        return run_state

    # Prepare snapshots BEFORE Step 4
    files_in_scope = [p["file"] for p in metadata.get("parts", [])]
    snapshots = create_backup_snapshots(files_in_scope, run_id, cad_dir, output_dir)
    run_state.snapshots = snapshots

    # Export BEFORE preview image
    run_dir = os.path.join(output_dir, run_id)
    os.makedirs(run_dir, exist_ok=True)
    before_png = os.path.join(run_dir, "before_preview.png")
    try:
        adapter.export_preview(target_cad_path, before_png)
        run_state.before_preview_path = before_png
    except Exception as e:
        print(f"Before preview notice: {e}")

    # Step 4: Apply CAD Change
    t0 = time.monotonic()
    try:
        res = adapter.set_parameter(
            target_cad_path,
            run_state.instruction.parameter,
            run_state.instruction.to_value
        )
        dt4 = time.monotonic() - t0
        run_state.timing_records.append(StepTimer(
            step_no=4, step_name="apply_change", duration_seconds=dt4,
            manual_estimate_minutes=manual_estimates.get("apply_change", 20.0)
        ))
        
        log_audit_event(
            run_id=run_id, change_id=eco.change_id, step_no=4, step_name="apply_change",
            actor_type="system", actor_name="freecad_adapter", action="set_parameter",
            target=target_cad_path,
            input_data={"parameter": run_state.instruction.parameter, "value": run_state.instruction.to_value},
            output_data=res, status="ok" if res.get("recompute_ok") else "error",
            details=f"Parametric edit applied. Recompute ok: {res.get('recompute_ok')}.",
            db_path=db_path
        )
        
        if not res.get("recompute_ok"):
            raise RuntimeError(f"CAD Recompute Error: {res.get('errors')}")
    except Exception as e:
        # Auto Rollback on Step 4 Failure
        perform_rollback(run_state.snapshots)
        run_state.status = "FAILED_ROLLED_BACK"
        run_state.error_message = f"CAD Edit Failed: {e}"
        closeout_run(run_state, "FAILED_ROLLED_BACK", "system", run_state.error_message, db_path=db_path)
        return run_state

    # Export AFTER preview image
    after_png = os.path.join(run_dir, "after_preview.png")
    try:
        adapter.export_preview(target_cad_path, after_png)
        run_state.after_preview_path = after_png
    except Exception as e:
        print(f"After preview notice: {e}")

    # Step 5: Dependency Analysis
    t0 = time.monotonic()
    try:
        impacts = analyze_impact(run_state.instruction.part, run_state.instruction, metadata, adapter, cad_dir)
        run_state.impact_items = impacts
        
        # Render Graph Image
        G = build_dependency_graph(metadata, adapter, cad_dir)
        graph_png = os.path.join(run_dir, "dependency_graph.png")
        render_dependency_graph(G, run_state.instruction.part, graph_png)
        run_state.graph_image_path = graph_png
        
        dt5 = time.monotonic() - t0
        run_state.timing_records.append(StepTimer(
            step_no=5, step_name="dependency_analysis", duration_seconds=dt5,
            manual_estimate_minutes=manual_estimates.get("dependency_analysis", 45.0)
        ))
        log_audit_event(
            run_id=run_id, change_id=eco.change_id, step_no=5, step_name="dependency_analysis",
            actor_type="system", actor_name="dependency_engine", action="graph_analysis",
            target=run_state.instruction.part, input_data={"part": run_state.instruction.part},
            output_data={"impact_count": len(impacts)}, status="ok",
            details=f"Discovered {len(impacts)} downstream impact items.", db_path=db_path
        )
    except Exception as e:
        perform_rollback(run_state.snapshots)
        run_state.status = "FAILED_ROLLED_BACK"
        run_state.error_message = f"Dependency Analysis Failed: {e}"
        closeout_run(run_state, "FAILED_ROLLED_BACK", "system", run_state.error_message, db_path=db_path)
        return run_state

    # Step 6: Rebuild Downstream
    t0 = time.monotonic()
    try:
        impacts = rebuild_downstream(run_state.impact_items, adapter, cad_dir)
        run_state.impact_items = impacts
        
        # Record post-change hashes
        run_state.snapshots = update_post_change_hashes(run_state.snapshots)
        
        dt6 = time.monotonic() - t0
        run_state.timing_records.append(StepTimer(
            step_no=6, step_name="rebuild_downstream", duration_seconds=dt6,
            manual_estimate_minutes=manual_estimates.get("rebuild_downstream", 120.0)
        ))
        log_audit_event(
            run_id=run_id, change_id=eco.change_id, step_no=6, step_name="rebuild_downstream",
            actor_type="system", actor_name="rebuilder_module", action="rebuild_files",
            target=run_state.change_id, input_data={"count": len(impacts)},
            output_data={"results": [i.rebuild_status for i in impacts]}, status="ok",
            details="Group A files rebuilt. Group B files flagged.", db_path=db_path
        )
    except Exception as e:
        perform_rollback(run_state.snapshots)
        run_state.status = "FAILED_ROLLED_BACK"
        run_state.error_message = f"Rebuild Failed: {e}"
        closeout_run(run_state, "FAILED_ROLLED_BACK", "system", run_state.error_message, db_path=db_path)
        return run_state

    # Step 7: Generate Report
    t0 = time.monotonic()
    try:
        generate_pdf_report(run_state, db_path=db_path, output_dir=output_dir)
        dt7 = time.monotonic() - t0
        run_state.timing_records.append(StepTimer(
            step_no=7, step_name="generate_report", duration_seconds=dt7,
            manual_estimate_minutes=manual_estimates.get("generate_report", 30.0)
        ))
        log_audit_event(
            run_id=run_id, change_id=eco.change_id, step_no=7, step_name="generate_report",
            actor_type="system", actor_name="report_generator", action="render_pdf",
            target=run_state.pdf_report_path or run_state.html_report_path,
            input_data={"run_id": run_id}, output_data={"pdf": run_state.pdf_report_path},
            status="ok", details="PDF impact report generated.", db_path=db_path
        )
    except Exception as e:
        print(f"Report generation notice: {e}")

    run_state.status = "AWAITING_REVIEW"
    return run_state
