# Demo Walkthrough Script — CAD ECO Automation (POC)

**Duration:** 5–10 Minutes  
**Target Audience:** Engineering Leadership & Product Operations

---

## Demo Agenda & Sequence

### 1. Introduction & Context (1 Minute)
- **Goal:** Show how AI + CAD API automation replaces manual CAD dependency tracking across interlinked assemblies and drawings.
- **Key Point:** Highlight that the LLM *interprets* the change order text, but all CAD modifications and graph rebuilds are performed deterministically by FreeCAD Python API scripts.

---

### 2. Dataset Setup & Initial State (1 Minute)
1. Open Streamlit UI (`streamlit run app.py`) or show the sample CAD set in `data/cad/`.
2. Point out the sample assembly hierarchy:
   - `Bracket.FCStd` (Target Part: `hole_dia = 6 mm`)
   - `BasePlate.FCStd` (Compatibility part, hole 6 mm)
   - `Bolt.FCStd` (Fastener, shank 6 mm)
   - `BracketSubAssembly.FCStd` (Sub-assembly linking Bracket + BasePlate + Bolt)
   - `TopLevelProduct.FCStd` (Main product linking SubAssembly + CoverPlate)
   - `Bracket_Drawing.FCStd` & `SubAssembly_Drawing.FCStd` (TechDraw drawings)
   - `CoverPlate.FCStd` (Control case part — should NOT be falsely impacted)

---

### 3. Golden Case Execution — Approval Flow (`ECO-0001`) (3 Minutes)
1. Select **`ECO-0001`** ("Increase bracket mounting holes for M8 bolts").
2. Enter Operator Identity: `Operator_Alex`.
3. Click **🚀 Run Automation Pipeline**.
4. Review the **"Understood As"** card:
   - Target Part: `Bracket`
   - Parameter: `hole_dia` (`6 mm` → `8 mm`)
   - Validation: **PASSED**
5. Inspect the 3D Before / After preview renders and bounding box evidence.
6. Inspect the **Downstream Impact Table**:
   - `BracketSubAssembly`, `TopLevelProduct`, `Bracket_Drawing`, `SubAssembly_Drawing` → **Group A (Auto-rebuilt OK)**.
   - `BasePlate`, `Bolt` → **Group B (Flagged compatibility, 2 mm clearance mismatch)**.
7. Enter Reviewer Name (`Lead_Engineer`) and click **✅ APPROVE CHANGE**.
8. Download and open the generated **PDF Impact Report**.

---

### 4. Rejection & Verified Rollback Flow (`ECO-0001` Re-run) (2 Minutes)
1. Click **🔄 Reset Sample CAD Dataset** in sidebar to return files to pristine state.
2. Run pipeline for **`ECO-0001`**.
3. In Step 8 (Human Review), enter Reviewer Name (`Quality_Lead`), add comment *"Bolt specification must be updated in PLM prior to bracket hole release"*, and click **❌ REJECT CHANGE & ROLLBACK**.
4. Show live verification:
   - Status updates to `REJECTED_ROLLED_BACK`.
   - Table displays pre-change SHA-256 hashes matching restored file SHA-256 hashes (`✅ Restored & Verified Match`).
5. Open PDF report to show embedded Rollback Audit section.

---

### 5. Invalid / Vague ECO Catching (`ECO-0003` & `ECO-0004`) (1 Minute)
1. Select **`ECO-0003`** ("Improve bracket design").
2. Click **Run Pipeline**.
3. Point out that validation halts pipeline with clear message: *"LLM could not interpret vague ECO"*.
4. Select **`ECO-0004`** (Mismatched item name).
5. Show validation halt: *"ECO affected_item mismatch"*.

---

### 6. Cryptographic Audit Log Verification (1 Minute)
1. Click **🔒 Verify Audit Log Integrity** in Streamlit sidebar.
2. Show cryptographic chain verification pass across all SQLite event records.
3. Export Audit Log to CSV / JSON.
