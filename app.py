import os
import json
import sqlite3
import pandas as pd
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

from cad_eco.pipeline import execute_pipeline
from cad_eco.review import submit_review_decision
from cad_eco.audit import fetch_run_audit_logs, verify_audit_chain, DB_PATH
from scripts.reset_samples import reset_samples
from cad_eco.viewer import render_cad_preview_component

st.set_page_config(
    page_title="AI-Assisted CAD ECO Automation POC",
    page_icon="⚙️",
    layout="wide"
)

# Custom Styling
st.markdown("""
<style>
    .main-header { font-size: 24px; font-weight: bold; color: #1e3a8a; margin-bottom: 5px; }
    .sub-header { font-size: 14px; color: #64748b; margin-bottom: 20px; }
    .card { background-color: #f8fafc; border: 1px solid #e2e8f0; padding: 15px; border-radius: 6px; margin-bottom: 15px; }
    .status-badge-approved { background-color: #16a34a; color: white; padding: 4px 10px; border-radius: 4px; font-weight: bold; }
    .status-badge-rejected { background-color: #dc2626; color: white; padding: 4px 10px; border-radius: 4px; font-weight: bold; }
    .status-badge-pending { background-color: #d97706; color: white; padding: 4px 10px; border-radius: 4px; font-weight: bold; }
</style>
""", unsafe_allow_html=True)

# Helper functions
def get_available_ecos():
    plm_dir = "data/plm"
    if not os.path.exists(plm_dir):
        return []
    return sorted([f.replace(".json", "") for f in os.listdir(plm_dir) if f.endswith(".json")])

def get_eco_db_status():
    if not os.path.exists(DB_PATH):
        return {}
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT change_id, status FROM eco_status")
    rows = cursor.fetchall()
    conn.close()
    return {r[0]: r[1] for r in rows}

# Sidebar
st.sidebar.title("⚙️ CAD ECO Control Panel")
operator_name = st.sidebar.text_input("Operator Identity (Required)", value="Engineer_1")

st.sidebar.markdown("---")
st.sidebar.subheader("Dataset Management")
if st.sidebar.button("🔄 Reset Sample CAD Dataset"):
    try:
        reset_samples()
        st.sidebar.success("Sample CAD dataset reset to pristine state!")
    except Exception as e:
        st.sidebar.error(f"Reset failed: {e}")

if st.sidebar.button("🔒 Verify Audit Log Integrity"):
    valid, msgs = verify_audit_chain(db_path=DB_PATH)
    if valid:
        st.sidebar.success(msgs[0])
    else:
        st.sidebar.error(msgs[0])

# Main Interface
st.markdown('<div class="main-header">AI-Assisted CAD Engineering Change Order Automation</div>', unsafe_allow_html=True)
st.markdown('<div class="sub-header">Proof-of-Concept System | Parametric CAD Modification & Dependency Impact Analysis</div>', unsafe_allow_html=True)

available_ecos = get_available_ecos()
db_statuses = get_eco_db_status()

if not available_ecos:
    st.warning("No ECO JSON files found in data/plm/")
    st.stop()

selected_eco = st.selectbox("Select Engineering Change Order (ECO)", available_ecos)

# Read selected ECO
with open(f"data/plm/{selected_eco}.json", "r", encoding="utf-8") as f:
    eco_data = json.load(f)

# Display ECO Details Card
st.markdown("### 📋 Change Order Overview")
col1, col2, col3, col4 = st.columns([2, 3, 2, 2])
with col1:
    st.write(f"**ECO ID:** {eco_data.get('change_id')}")
    st.write(f"**Priority:** {eco_data.get('priority', 'Normal')}")
with col2:
    st.write(f"**Title:** {eco_data.get('title')}")
    st.write(f"**Description:** {eco_data.get('description')}")
with col3:
    st.write(f"**Target Item:** `{eco_data.get('affected_item')}`")
    st.write(f"**Requested By:** {eco_data.get('requested_by')}")
with col4:
    current_status = db_statuses.get(selected_eco, "Not Started")
    st.write(f"**PLM Status:**")
    if "APPROVED" in current_status:
        st.markdown('<span class="status-badge-approved">APPROVED</span>', unsafe_allow_html=True)
    elif "REJECTED" in current_status:
        st.markdown('<span class="status-badge-rejected">REJECTED</span>', unsafe_allow_html=True)
    else:
        st.markdown(f'<span class="status-badge-pending">{current_status}</span>', unsafe_allow_html=True)

st.markdown("---")

# Session state for current run
if "active_run" not in st.session_state:
    st.session_state.active_run = None

run_col1, run_col2 = st.columns([1, 4])
with run_col1:
    if st.button("🚀 Run Automation Pipeline", use_container_width=True):
        if not operator_name.strip():
            st.error("Operator Identity is required before running.")
        else:
            with st.spinner("Executing Steps 1-7 (Intake, LLM Interpretation, CAD Edit, Graph Analysis, Rebuild, Report)..."):
                run_state = execute_pipeline(selected_eco, operator_name.strip())
                st.session_state.active_run = run_state
                st.rerun()

run_state = st.session_state.active_run

if run_state and run_state.change_id == selected_eco:
    st.markdown(f"## 🛠️ Run Results — ID: `{run_state.run_id}`")
    
    # Validation / Interpretation Card
    st.markdown("### 1. Change Interpretation & LLM Validation")
    if run_state.instruction and run_state.validation:
        if run_state.validation.is_valid:
            st.success(run_state.validation.ai_summary)
            inst_col1, inst_col2, inst_col3, inst_col4 = st.columns(4)
            inst_col1.metric("Target Part", run_state.instruction.part)
            inst_col2.metric("Feature / Parameter", f"{run_state.instruction.feature} ({run_state.instruction.parameter})")
            inst_col3.metric("Change Value", f"{run_state.instruction.from_value} → {run_state.instruction.to_value} {run_state.instruction.unit}")
            inst_col4.metric("LLM Confidence Note", run_state.instruction.confidence_note)
        else:
            st.error("❌ Change Interpretation Validation Failed:")
            for err in run_state.validation.errors:
                st.write(f"- ⚠️ {err}")
    elif run_state.error_message:
        st.error(f"❌ Execution Failed: {run_state.error_message}")
        
    st.markdown("---")
    
    # Step Checklist
    st.markdown("### 2. Execution Pipeline Checklist")
    chk_col1, chk_col2, chk_col3, chk_col4, chk_col5, chk_col6 = st.columns(6)
    chk_col1.markdown("✓ **1. Intake**")
    chk_col2.markdown("✓ **2. LLM Interpret**" if run_state.instruction else "✗ **2. Interpret**")
    chk_col3.markdown("✓ **3. Part Locator**" if run_state.target_cad_path else "✗ **3. Locator**")
    chk_col4.markdown("✓ **4. CAD Edit**" if run_state.after_preview_path else "✗ **4. CAD Edit**")
    chk_col5.markdown("✓ **5. Graph Analysis**" if run_state.graph_image_path else "✗ **5. Graph**")
    chk_col6.markdown("✓ **6. Rebuild**" if run_state.impact_items else "✗ **6. Rebuild**")
    
    st.markdown("---")
    
    # 3D Previews & Geometry Evidence
    st.markdown("### 3. Visual 3D Previews & CAD Geometry Evidence")
    
    view_tab1, view_tab2 = st.tabs(["🎮 Interactive 3D CAD Viewports", "🖼️ FreeCAD Snapshot Comparison"])
    
    with view_tab1:
        prev_col1, prev_col2 = st.columns(2)
        with prev_col1:
            st.markdown("#### BEFORE Change (Interactive FreeCAD View)")
            if run_state.before_preview_path and os.path.exists(run_state.before_preview_path):
                render_cad_preview_component(
                    run_state.before_preview_path,
                    title="BEFORE: " + os.path.basename(run_state.target_cad_path or "Model"),
                    height=420
                )
            else:
                st.info("No pre-change preview available.")
                
        with prev_col2:
            st.markdown("#### AFTER Change (Interactive FreeCAD View)")
            if run_state.after_preview_path and os.path.exists(run_state.after_preview_path):
                render_cad_preview_component(
                    run_state.after_preview_path,
                    title="AFTER: " + os.path.basename(run_state.target_cad_path or "Model"),
                    height=420
                )
            else:
                st.info("No post-change preview available.")
                
    with view_tab2:
        img_col1, img_col2 = st.columns(2)
        with img_col1:
            st.markdown("#### BEFORE Change")
            if run_state.before_preview_path and os.path.exists(run_state.before_preview_path):
                st.image(run_state.before_preview_path, caption="BEFORE Change (FreeCAD View)", width='stretch')
        with img_col2:
            st.markdown("#### AFTER Change")
            if run_state.after_preview_path and os.path.exists(run_state.after_preview_path):
                st.image(run_state.after_preview_path, caption="AFTER Change (FreeCAD View)", width='stretch')
            
    st.markdown("---")
    
    # Downstream Impact Table & Graph
    st.markdown("### 4. Downstream Impact Analysis & Dependency Scope")
    g_col1, g_col2 = st.columns([3, 2])
    with g_col1:
        if run_state.impact_items:
            impact_df = pd.DataFrame([{
                "ID": item.id,
                "File": item.file,
                "Type": item.type,
                "Discovered Via": item.discovered_via,
                "Classification": item.classification,
                "Rebuild Status": item.rebuild_status,
                "Notes": item.notes
            } for item in run_state.impact_items])
            st.dataframe(impact_df, use_container_width=True)
    with g_col2:
        if run_state.graph_image_path and os.path.exists(run_state.graph_image_path):
            st.image(run_state.graph_image_path, caption="Dependency Graph View", use_container_width=True)
            
    st.markdown("---")
    
    # Flagged Judgement Items
    st.markdown("### 5. Flagged Judgement Items (Requires Engineering Decision)")
    flagged = [i for i in run_state.impact_items if "Group B" in i.classification]
    if flagged:
        for item in flagged:
            with st.expander(f"⚠️ Flagged: {item.id} ({item.file})", expanded=True):
                st.write(f"**Reason:** {item.notes}")
                if item.numeric_check and "message" in item.numeric_check:
                    st.warning(f"**Concrete Mismatch:** {item.numeric_check['message']}")
    else:
        st.info("No items flagged for manual compatibility review.")
        
    st.markdown("---")
    
    # Rollback Information Card (If rolled back)
    if "ROLLED_BACK" in run_state.status:
        st.markdown("### ⏪ Rollback Verification Details")
        st.error(f"Rollback Triggered. Final Status: {run_state.status}")
        snap_df = pd.DataFrame([{
            "File": s.file_name,
            "Original Path": s.original_path,
            "SHA-256 Before": s.sha256_before[:16] + "...",
            "SHA-256 Restored": (s.rollback_sha256 or "")[:16] + "...",
            "Verified Match": "✅ YES" if s.verified else "❌ NO"
        } for s in run_state.snapshots])
        st.dataframe(snap_df, use_container_width=True)
        st.markdown("---")
        
    # Step 8: Human Review Decision Card
    st.markdown("### 6. Human Review & Engineering Decision (Step 8)")
    
    if run_state.status in ["AWAITING_REVIEW", "IN_PROGRESS"]:
        with st.form("review_form"):
            rev_name = st.text_input("Reviewer Identity (Name / ID, Required)", value="Lead_Engineer")
            rev_comment = st.text_area("Reviewer Comments", value="Proceed with approval.")
            confirm_err = st.checkbox("Confirm approval despite any warnings / rebuild errors (if applicable)")
            
            btn_col1, btn_col2 = st.columns(2)
            with btn_col1:
                approve_submitted = st.form_submit_button("✅ APPROVE CHANGE", use_container_width=True)
            with btn_col2:
                reject_submitted = st.form_submit_button("❌ REJECT CHANGE & ROLLBACK", use_container_width=True)
                
            if approve_submitted:
                if not rev_name.strip():
                    st.error("Reviewer Identity is required.")
                else:
                    try:
                        updated_state = submit_review_decision(
                            run_state, "approve", rev_name.strip(), rev_comment, confirm_errors=confirm_err
                        )
                        st.session_state.active_run = updated_state
                        st.success("Change APPROVED! PLM status updated and PDF report generated.")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Approval failed: {e}")
                        
            if reject_submitted:
                if not rev_name.strip():
                    st.error("Reviewer Identity is required.")
                else:
                    try:
                        updated_state = submit_review_decision(
                            run_state, "reject", rev_name.strip(), rev_comment, confirm_errors=confirm_err
                        )
                        st.session_state.active_run = updated_state
                        st.warning("Change REJECTED! Automatic rollback performed and SHA-256 verified.")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Rejection failed: {e}")
    else:
        st.info(f"Final Decision Reached: **{run_state.status}** by `{run_state.reviewer_name}` on {run_state.review_timestamp}")
        st.write(f"**Comment:** {run_state.reviewer_comment}")
        
    st.markdown("---")
    
    # Reports & Downloads
    st.markdown("### 7. Reports & Exportable Audit Records")
    dl_col1, dl_col2, dl_col3, dl_col4 = st.columns(4)
    
    if run_state.pdf_report_path and os.path.exists(run_state.pdf_report_path):
        with open(run_state.pdf_report_path, "rb") as pdf_file:
            dl_col1.download_button("📄 Download PDF Report", pdf_file.read(), file_name=f"ECO_Report_{run_state.change_id}.pdf", mime="application/pdf")
            
    if run_state.html_report_path and os.path.exists(run_state.html_report_path):
        with open(run_state.html_report_path, "r", encoding="utf-8") as html_file:
            dl_col2.download_button("🌐 Download HTML Report", html_file.read(), file_name=f"ECO_Report_{run_state.change_id}.html", mime="text/html")
            
    # Audit log exports
    audit_records = fetch_run_audit_logs(run_state.run_id)
    if audit_records:
        audit_dicts = [a.model_dump() for a in audit_records]
        audit_df = pd.DataFrame(audit_dicts)
        
        dl_col3.download_button("📊 Export Audit CSV", audit_df.to_csv(index=False), file_name=f"Audit_{run_state.run_id}.csv", mime="text/csv")
        dl_col4.download_button("📦 Export Audit JSON", json.dumps(audit_dicts, indent=2), file_name=f"Audit_{run_state.run_id}.json", mime="application/json")
        
        with st.expander("🔍 View Complete Cryptographic Audit Trail"):
            st.dataframe(audit_df, use_container_width=True)
