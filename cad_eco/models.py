from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field

class ECOInput(BaseModel):
    change_id: str
    title: str
    description: str
    affected_item: str
    requested_by: str
    priority: str = "Normal"
    raised_by_user: Optional[str] = None

class ChangeInstruction(BaseModel):
    part: str = Field(description="The target part ID, e.g. Bracket")
    feature: str = Field(description="The feature being changed, e.g. mounting holes")
    parameter: str = Field(description="The named CAD spreadsheet parameter, e.g. hole_dia")
    from_value: float = Field(description="The starting parameter value")
    to_value: float = Field(description="The requested parameter value")
    unit: str = Field(description="The unit of measurement, e.g. mm")
    confidence_note: str = Field(description="LLM reasoning note")

class ValidationResult(BaseModel):
    is_valid: bool
    errors: List[str] = []
    instruction: Optional[ChangeInstruction] = None
    ai_summary: Optional[str] = None

class ImpactItem(BaseModel):
    id: str
    file: str
    type: str  # part, assembly, drawing
    discovered_via: str  # link, rule
    path_from_changed: List[str]
    classification: str  # Group A (Auto-rebuild), Group B (Flagged compatibility)
    rebuild_status: str  # Changed, Rebuilt OK, Rebuilt with errors, Flagged, Skipped
    notes: str = ""
    numeric_check: Optional[Dict[str, Any]] = None

class SnapshotRecord(BaseModel):
    file_name: str
    original_path: str
    backup_path: str
    sha256_before: str
    sha256_after: Optional[str] = None
    rollback_sha256: Optional[str] = None
    verified: Optional[bool] = None

class AuditRecord(BaseModel):
    event_id: Optional[int] = None
    run_id: str
    change_id: str
    timestamp_utc: str
    step_no: int
    step_name: str
    actor_type: str  # system, llm, human
    actor_name: str
    action: str
    target: str
    input_json: str
    output_json: str
    status: str  # ok, warn, error
    details: str
    hash_before: Optional[str] = ""
    hash_after: Optional[str] = ""
    prev_event_hash: Optional[str] = ""
    event_hash: Optional[str] = ""

class StepTimer(BaseModel):
    step_no: int
    step_name: str
    duration_seconds: float
    manual_estimate_minutes: float

class RunState(BaseModel):
    run_id: str
    change_id: str
    operator_name: str
    eco: ECOInput
    instruction: Optional[ChangeInstruction] = None
    validation: Optional[ValidationResult] = None
    target_cad_path: Optional[str] = None
    impact_items: List[ImpactItem] = []
    snapshots: List[SnapshotRecord] = []
    timing_records: List[StepTimer] = []
    status: str = "PENDING"  # PENDING, IN_PROGRESS, AWAITING_REVIEW, APPROVED, REJECTED_ROLLED_BACK, FAILED_ROLLED_BACK, ROLLBACK_FAILED
    reviewer_name: Optional[str] = None
    reviewer_comment: Optional[str] = None
    review_timestamp: Optional[str] = None
    before_preview_path: Optional[str] = None
    after_preview_path: Optional[str] = None
    graph_image_path: Optional[str] = None
    pdf_report_path: Optional[str] = None
    html_report_path: Optional[str] = None
    error_message: Optional[str] = None
