import os
import sqlite3
import pytest

from cad_eco.audit import (
    init_audit_db,
    log_audit_event,
    verify_audit_chain,
    fetch_run_audit_logs
)

def test_audit_log_append_and_triggers(tmp_path):
    db_file = str(tmp_path / "test_audit.db")
    init_audit_db(db_file)
    
    rec1 = log_audit_event(
        run_id="run_1", change_id="ECO-0001", step_no=1, step_name="intake",
        actor_type="system", actor_name="intake_module", action="read_eco", target="ECO-0001",
        input_data={"eco_id": "ECO-0001"}, output_data={"status": "ok"}, status="ok", details="Read ECO",
        db_path=db_file
    )
    
    rec2 = log_audit_event(
        run_id="run_1", change_id="ECO-0001", step_no=2, step_name="interpreter",
        actor_type="llm", actor_name="qwen/qwen3.8-27b", action="parse_eco", target="Bracket",
        input_data={"prompt": "test"}, output_data={"part": "Bracket"}, status="ok", details="Parsed ECO",
        db_path=db_file
    )
    
    logs = fetch_run_audit_logs("run_1", db_file)
    assert len(logs) == 2
    
    # Test hash chain verification
    valid, msgs = verify_audit_chain("run_1", db_file)
    assert valid is True
    
    # Test SQLite triggers blocking UPDATE and DELETE
    conn = sqlite3.connect(db_file)
    cursor = conn.cursor()
    
    with pytest.raises(sqlite3.Error, match="append-only"):
        cursor.execute("UPDATE audit_log SET details = 'tampered' WHERE event_id = 1")
        
    with pytest.raises(sqlite3.Error, match="append-only"):
        cursor.execute("DELETE FROM audit_log WHERE event_id = 1")
        
    conn.close()
