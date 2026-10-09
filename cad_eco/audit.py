import os
import sqlite3
import json
import hashlib
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional, Tuple

from cad_eco.models import AuditRecord

DB_PATH = os.path.abspath(os.path.join(os.getcwd(), "data", "audit.db"))

def init_audit_db(db_path: str = DB_PATH):
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS audit_log (
        event_id INTEGER PRIMARY KEY AUTOINCREMENT,
        run_id TEXT NOT NULL,
        change_id TEXT NOT NULL,
        timestamp_utc TEXT NOT NULL,
        step_no INTEGER NOT NULL,
        step_name TEXT NOT NULL,
        actor_type TEXT NOT NULL,
        actor_name TEXT NOT NULL,
        action TEXT NOT NULL,
        target TEXT NOT NULL,
        input_json TEXT NOT NULL,
        output_json TEXT NOT NULL,
        status TEXT NOT NULL,
        details TEXT NOT NULL,
        hash_before TEXT,
        hash_after TEXT,
        prev_event_hash TEXT,
        event_hash TEXT NOT NULL
    )
    """)
    
    # Create SQLite triggers to block UPDATE and DELETE to enforce append-only semantics
    cursor.execute("""
    CREATE TRIGGER IF NOT EXISTS prevent_audit_update
    BEFORE UPDATE ON audit_log
    BEGIN
        SELECT RAISE(FAIL, 'Audit log is append-only. UPDATE operations are forbidden.');
    END;
    """)
    
    cursor.execute("""
    CREATE TRIGGER IF NOT EXISTS prevent_audit_delete
    BEFORE DELETE ON audit_log
    BEGIN
        SELECT RAISE(FAIL, 'Audit log is append-only. DELETE operations are forbidden.');
    END;
    """)
    
    # Create eco_status write-back table for mock PLM
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS eco_status (
        change_id TEXT PRIMARY KEY,
        run_id TEXT NOT NULL,
        status TEXT NOT NULL,
        updated_by TEXT NOT NULL,
        timestamp_utc TEXT NOT NULL,
        comment TEXT
    )
    """)
    
    conn.commit()
    conn.close()

def log_audit_event(
    run_id: str,
    change_id: str,
    step_no: int,
    step_name: str,
    actor_type: str,
    actor_name: str,
    action: str,
    target: str,
    input_data: Any,
    output_data: Any,
    status: str,
    details: str,
    hash_before: str = "",
    hash_after: str = "",
    db_path: str = DB_PATH
) -> AuditRecord:
    init_audit_db(db_path)
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    cursor.execute("SELECT event_hash FROM audit_log ORDER BY event_id DESC LIMIT 1")
    row = cursor.fetchone()
    prev_event_hash = row[0] if row else "GENESIS_HASH_00000000000000000000000000000000000000000000000000000000"
    
    timestamp_utc = datetime.now(timezone.utc).isoformat()
    input_json = json.dumps(input_data) if not isinstance(input_data, str) else input_data
    output_json = json.dumps(output_data) if not isinstance(output_data, str) else output_data
    
    canonical_str = f"{prev_event_hash}|{run_id}|{change_id}|{timestamp_utc}|{step_no}|{step_name}|{actor_type}|{actor_name}|{action}|{target}|{input_json}|{output_json}|{status}|{details}|{hash_before}|{hash_after}"
    event_hash = hashlib.sha256(canonical_str.encode("utf-8")).hexdigest()
    
    cursor.execute("""
    INSERT INTO audit_log (
        run_id, change_id, timestamp_utc, step_no, step_name, actor_type, actor_name, action, target,
        input_json, output_json, status, details, hash_before, hash_after, prev_event_hash, event_hash
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        run_id, change_id, timestamp_utc, step_no, step_name, actor_type, actor_name, action, target,
        input_json, output_json, status, details, hash_before, hash_after, prev_event_hash, event_hash
    ))
    
    event_id = cursor.lastrowid
    conn.commit()
    conn.close()
    
    return AuditRecord(
        event_id=event_id,
        run_id=run_id,
        change_id=change_id,
        timestamp_utc=timestamp_utc,
        step_no=step_no,
        step_name=step_name,
        actor_type=actor_type,
        actor_name=actor_name,
        action=action,
        target=target,
        input_json=input_json,
        output_json=output_json,
        status=status,
        details=details,
        hash_before=hash_before,
        hash_after=hash_after,
        prev_event_hash=prev_event_hash,
        event_hash=event_hash
    )

def verify_audit_chain(run_id: Optional[str] = None, db_path: str = DB_PATH) -> Tuple[bool, List[str]]:
    init_audit_db(db_path)
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    if run_id:
        cursor.execute("SELECT * FROM audit_log WHERE run_id = ? ORDER BY event_id ASC", (run_id,))
    else:
        cursor.execute("SELECT * FROM audit_log ORDER BY event_id ASC")
        
    rows = cursor.fetchall()
    conn.close()
    
    messages = []
    if not rows:
        return True, ["Audit log is empty."]
        
    prev_hash = "GENESIS_HASH_00000000000000000000000000000000000000000000000000000000"
    for r in rows:
        event_id, r_run_id, r_change_id, r_ts, r_step_no, r_step_name, r_actor_type, r_actor_name, r_action, r_target, r_inp, r_out, r_status, r_details, r_hb, r_ha, r_prev, r_curr = r
        
        canonical_str = f"{r_prev}|{r_run_id}|{r_change_id}|{r_ts}|{r_step_no}|{r_step_name}|{r_actor_type}|{r_actor_name}|{r_action}|{r_target}|{r_inp}|{r_out}|{r_status}|{r_details}|{r_hb}|{r_ha}"
        expected_hash = hashlib.sha256(canonical_str.encode("utf-8")).hexdigest()
        
        if expected_hash != r_curr:
            messages.append(f"Tamper detected at event_id {event_id}: recorded hash {r_curr} != computed {expected_hash}")
            return False, messages
            
        prev_hash = r_curr
        
    return True, [f"Audit log cryptographic chain verified cleanly across {len(rows)} events."]

def fetch_run_audit_logs(run_id: str, db_path: str = DB_PATH) -> List[AuditRecord]:
    init_audit_db(db_path)
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM audit_log WHERE run_id = ? ORDER BY event_id ASC", (run_id,))
    rows = cursor.fetchall()
    conn.close()
    
    records = []
    for r in rows:
        records.append(AuditRecord(
            event_id=r[0], run_id=r[1], change_id=r[2], timestamp_utc=r[3],
            step_no=r[4], step_name=r[5], actor_type=r[6], actor_name=r[7],
            action=r[8], target=r[9], input_json=r[10], output_json=r[11],
            status=r[12], details=r[13], hash_before=r[14], hash_after=r[15],
            prev_event_hash=r[16], event_hash=r[17]
        ))
    return records
