# AI-Assisted CAD Engineering Change Order Automation (Full POC)

An end-to-end proof-of-concept (POC) system that ingests Engineering Change Orders (ECOs), interprets them using Groq LLM structured extraction, applies parametric CAD changes deterministically via FreeCAD's Python API, analyzes downstream assembly and drawing dependencies, auto-rebuilds reference files, flags compatibility items, provides hash-verified rollbacks upon rejection, and generates PDF impact reports with tamper-evident audit logs.

---

## 🚀 Quick Start & Setup Instructions

### 1. Prerequisites
- **OS:** Windows 11 / macOS / Linux
- **Python:** 3.10+ (Tested on Python 3.12.14)
- **FreeCAD:** 1.0+ or 1.1+ installed (`freecadcmd.exe` auto-detected in `%LOCALAPPDATA%\Programs\FreeCAD 1.1\bin\`, `C:\Program Files\FreeCAD 1.1\bin\`, or system PATH).

### 2. Virtual Environment & Dependencies
```powershell
# Create virtual environment
python -m venv venv
.\venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Install Playwright browser binary for automated PDF rendering
playwright install chromium
```

### 3. Environment Variables Configuration (`.env`)
Copy `.env.example` to `.env` and fill in your Groq API key:
```env
GROQ_API_KEY=gsk_your_groq_api_key_here
GROQ_MODEL=qwen/qwen3.8-27b
FREECAD_CMD=C:\Users\<username>\AppData\Local\Programs\FreeCAD 1.1\bin\freecadcmd.exe
```
*(Note: If `FREECAD_CMD` is omitted, the system automatically detects standard user and machine FreeCAD 1.1 and 1.0 installations).*

---

## 🏃 Execution Commands

### Environment Check (Phase 0)
```powershell
.\venv\Scripts\python.exe scripts\check_env.py
```

### Generate / Reset Sample CAD Dataset
```powershell
.\venv\Scripts\python.exe scripts\reset_samples.py
```

### Run Streamlit Web Application (UI)
```powershell
.\venv\Scripts\streamlit.exe run app.py
```

### Headless CLI Execution (Approve & Reject Flows)
```powershell
# Approve Flow
.\venv\Scripts\python.exe scripts\run_cli.py ECO-0001 --reviewer "Lead Engineer" --decision approve --reset

# Reject Flow (Triggers Automatic Rollback & SHA-256 Hash Verification)
.\venv\Scripts\python.exe scripts\run_cli.py ECO-0001 --reviewer "Quality Lead" --decision reject --comment "Clearing clearance issues" --reset
```

### Run Pytest Test Suite
```powershell
$env:PYTHONPATH="."
.\venv\Scripts\pytest.exe tests -v
```

---

## 📂 Repository Structure

```
cad-eco-poc/
├── README.md                  # Setup & execution guide
├── requirements.txt           # Python dependencies
├── .env.example               # Template environment configuration
├── .gitignore                 # Git ignore rules
├── config/
│   ├── settings.yaml          # Path and adapter settings
│   └── manual_baseline.yaml   # Manual effort baseline estimates
├── data/
│   ├── cad/                   # Generated sample .FCStd CAD files
│   ├── plm/                   # Mock PLM ECO JSON input files
│   ├── metadata.json          # Parts index & compatibility rules
│   └── audit.db               # SQLite append-only audit database
├── scripts/
│   ├── check_env.py           # Phase 0 environment validator
│   ├── generate_samples.py    # Builds sample CAD set (FreeCADCmd)
│   ├── spike_test.py          # Feasibility spike verification
│   ├── reset_samples.py       # Restores sample set to pristine state
│   └── run_cli.py             # Headless runner for automated tests
├── cad_eco/
│   ├── pipeline.py            # Fixed-order orchestrator (Steps 1-9)
│   ├── models.py              # Pydantic data schemas
│   ├── intake.py              # Step 1: ECO Intake
│   ├── interpreter.py         # Step 2: Groq LLM interpretation & code validation
│   ├── locator.py             # Step 3: CAD file locator
│   ├── viewer.py              # WebGL / Three.js interactive 3D CAD viewport component
│   ├── adapters/
│   │   ├── base.py            # Abstract CADAdapter base class
│   │   ├── freecad_adapter.py # Subprocess adapter launcher
│   │   └── freecad_worker.py  # Worker script executing inside FreeCADCmd
│   ├── dependency_engine.py   # Step 5: NetworkX dependency graph analysis
│   ├── rebuilder.py           # Step 6: Downstream assembly & drawing rebuilder
│   ├── snapshot.py            # Pre-change backup, SHA-256 hashing & rollback
│   ├── timing.py              # Monotonic timing & manual effort comparison
│   ├── graph_render.py        # Dependency graph rendering
│   ├── report.py              # Step 7: HTML -> PDF report generation
│   ├── review.py              # Step 8: Human review & decision handler
│   ├── closeout.py            # Step 9: PLM status write-back
│   └── audit.py               # SQLite append-only audit log with hash-chaining
├── templates/
│   └── report.html.j2         # Jinja2 report template
├── tests/                     # Pytest suite
├── docs/
    ├── ARCHITECTURE.md        # Architecture overview note
    └── DEMO_SCRIPT.md          # 5-10 minute demo walkthrough script
└── sample/                    # Standalone Lightweight Sample POC (Isolated sub-repo)
    ├── README.md              # 7-step client presentation guide
    ├── requirements.txt       # Minimal dependencies
    ├── run.bat / run.ps1      # 1-click standalone launchers
    ├── app.py                 # Client Demonstration Streamlit UI
    └── cad/                   # 4 dedicated sample CAD models
```

---

## 🎁 Standalone Sample Demonstration (`sample/`)

In accordance with the **Sample POC Brief**, a dedicated, 100% self-contained demonstration sub-repository is located in [`sample/`](sample/).

It has **no dependencies on `cad-eco-poc`** and features:
- **1-Click Launchers**: Double-click [`sample/run.bat`](sample/run.bat) or run `.\sample\run.ps1`.
- **Dedicated Local Environment**: Has its own isolated `.venv/` and `.env`.
- **Exact 7-Step Presentation Flow**: Tailored specifically for client discussions:
  1. Baseline Part & Dependent Assemblies View
  2. Natural Language Request Input
  3. AI Understanding Card
  4. Deterministic CAD Execution
  5. Side-by-Side 3D Model Inspection (Interactive WebGL + FreeCAD Metallic Shading)
  6. Downstream Assembly & Drawing Impact Tracing
  7. Executive Change-Impact Summary Card

To run the standalone sample alone:
```powershell
cd sample
.\run.bat
```

---

## 🎯 Acceptance Criteria & Verified Features

1. **No Manual CAD Edits**: All parametric change orders are executed via FreeCAD's Python API (`Spreadsheet` alias edits & `recompute()`).
2. **LLM Untrusted**: The LLM parses ECO text to JSON; strict code validation validates parts, features, min/max bounds, units, `affected_item` matching, and live CAD parameter pre-checks.
3. **100% Impact Discovery**: All downstream assemblies and drawings appear in the impact graph; `CoverPlate` control case is excluded.
4. **Flagged Compatibility Items**: Group B items (`BasePlate`, `Bolt`) are flagged for manual review with concrete calculated numeric mismatches.
5. **Interactive 3D WebGL Visualization**: Full in-browser 3D WebGL CAD viewer powered by Three.js with orbit, pan, zoom, FreeCAD-style metallic shading, and clean feature edges.
6. **Verified Rollback**: Rejection or failure triggers SHA-256 backup restoration, verified with cryptographic hash checks and embedded in PDF reports.
7. **Append-Only Audit Log**: SQLite triggers block `UPDATE` and `DELETE`. Events are cryptographically hash-chained (`event_hash = sha256(prev_hash + row)`).
8. **Telemetry & PDF Reports**: Measures automated timing, compares against manual baseline estimates, and generates Playwright-rendered PDF reports with 3D previews and graph diagrams.
