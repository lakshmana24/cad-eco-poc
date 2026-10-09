# System Architecture — AI-Assisted CAD Engineering Change Order Automation (POC)

## Overview
This system automates the processing of Engineering Change Orders (ECOs) by coupling Large Language Model (LLM) interpretation with deterministic FreeCAD Python API execution, dependency graph tracking, automated drawing/assembly rebuilds, append-only cryptographic audit logging, and human-in-the-loop review.

```
[ Mock PLM ] -> [ ECO Intake ] -> [ Groq LLM Interpreter ] -> [ Code Validation ] -> [ CAD Locator ]
                                                                                            |
[ Audit Log (SQLite) ] <------------- [ Verified Rollback ] <--- [ Human Review ] <--- [ CAD Adapter ]
                                                                                            |
[ PDF / HTML Report ] <------------------------------------------------------- [ Dependency Engine ]
```

## Key Architectural Principles

1. **Strict LLM Separation**:
   - The LLM (*Groq `qwen/qwen3.8-27b`*) never touches CAD geometry or files directly.
   - It parses natural language ECO descriptions into structured JSON parameters (`part`, `feature`, `parameter`, `from_value`, `to_value`, `unit`).
   - Every LLM instruction is strictly validated in Python against metadata schemas, physical min/max bounds, part parameter white-lists, unit specs, and live CAD file pre-checks.

2. **Subprocess CAD Isolation Adapter (`CADAdapter`)**:
   - `FreeCADAdapter` runs `freecad_worker.py` inside a headless `FreeCADCmd` subprocess using JSON communication.
   - Streamlit and core orchestrator logic never import FreeCAD directly, preserving portable multi-CAD abstraction for future SolidWorks/NX adapters.

3. **Deterministic Dependency Graph**:
   - Built using `networkx` directed graphs combining live FreeCAD `App::Link` document references, `Document.xml` archive inspection, and explicit `metadata.json` rules.
   - Downstream items are categorized into:
     - **Group A (Reference Dependents)**: Assemblies and TechDraw drawings (auto-rebuilt via API).
     - **Group B (Compatibility Dependents)**: Linked parts with matching parameters (e.g. BasePlate, Bolt) — flagged only, never auto-changed. Concrete numeric clearance/mismatch is calculated and reported.

4. **Cryptographic SHA-256 Backups & Guaranteed Rollback**:
   - SHA-256 pre-change snapshots are recorded for all CAD files in scope prior to modification.
   - Any rejection or post-step-4 failure triggers an automatic, idempotent rollback that restores original files and cryptographically verifies restored SHA-256 hashes.

5. **Append-Only Hash-Chained Audit Log**:
   - Logged to SQLite (`data/audit.db`) with `UPDATE` and `DELETE` blocked via SQLite triggers.
   - Each event is hash-chained (`event_hash = sha256(prev_event_hash + canonical_row)`), providing tamper-evident traceability.

6. **Manual vs. Automated Performance Telemetry**:
   - Times every step with a monotonic clock and compares against baseline manual effort estimates stored in `config/manual_baseline.yaml`.
