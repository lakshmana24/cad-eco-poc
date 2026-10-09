import os
import base64
import json
from jinja2 import Environment, FileSystemLoader

from cad_eco.models import RunState
from cad_eco.timing import generate_time_comparison_summary
from cad_eco.audit import fetch_run_audit_logs, verify_audit_chain

TEMPLATES_DIR = os.path.abspath(os.path.join(os.getcwd(), "templates"))

def encode_image_base64(img_path: str) -> str:
    if not img_path or not os.path.exists(img_path):
        return ""
    with open(img_path, "rb") as f:
        return base64.b64encode(f.read()).decode("utf-8")

def generate_pdf_report(
    run_state: RunState,
    db_path: str = "data/audit.db",
    output_dir: str = "output/runs"
) -> RunState:
    run_dir = os.path.join(output_dir, run_state.run_id)
    os.makedirs(run_dir, exist_ok=True)
    
    html_path = os.path.join(run_dir, "report.html")
    pdf_path = os.path.join(run_dir, "report.pdf")
    
    # 1. Base64 encode images
    before_b64 = encode_image_base64(run_state.before_preview_path)
    after_b64 = encode_image_base64(run_state.after_preview_path)
    graph_b64 = encode_image_base64(run_state.graph_image_path)
    
    # 2. Timing summary
    timing_summary = generate_time_comparison_summary(run_state.timing_records)
    
    # 3. Audit logs & verification
    audit_logs = fetch_run_audit_logs(run_state.run_id, db_path)
    chain_ok, chain_msgs = verify_audit_chain(run_state.run_id, db_path)
    audit_chain_msg = chain_msgs[0] if chain_msgs else "Verified"
    
    # Banner class
    banner_class = "pending"
    if run_state.status == "APPROVED":
        banner_class = "approved"
    elif "REJECTED" in run_state.status:
        banner_class = "rejected"
    elif "FAILED" in run_state.status:
        banner_class = "failed"
        
    env = Environment(loader=FileSystemLoader(TEMPLATES_DIR))
    template = env.get_template("report.html.j2")
    
    rendered_html = template.render(
        run=run_state,
        before_img_base64=before_b64,
        after_img_base64=after_b64,
        graph_img_base64=graph_b64,
        timing_summary=timing_summary,
        audit_logs=audit_logs,
        audit_chain_msg=audit_chain_msg,
        banner_class=banner_class,
        llm_model=os.getenv("GROQ_MODEL", "qwen/qwen3.8-27b")
    )
    
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(rendered_html)
        
    run_state.html_report_path = html_path
    
    # 4. Generate PDF using Playwright or WeasyPrint fallback
    pdf_generated = False
    
    # Strategy A: Playwright
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page()
            page.set_content(rendered_html)
            page.pdf(path=pdf_path, format="A4", print_background=True)
            browser.close()
            pdf_generated = True
            print(f"Generated PDF via Playwright at {pdf_path}")
    except Exception as e:
        safe_msg = str(e).encode('ascii', 'replace').decode('ascii')
        print(f"Playwright PDF notice: {safe_msg}")
        
    # Strategy B: WeasyPrint fallback if Playwright fails
    if not pdf_generated:
        try:
            from weasyprint import HTML
            HTML(string=rendered_html).write_pdf(pdf_path)
            pdf_generated = True
            print(f"Generated PDF via WeasyPrint at {pdf_path}")
        except Exception as e:
            safe_msg = str(e).encode('ascii', 'replace').decode('ascii')
            print(f"WeasyPrint PDF notice: {safe_msg}")
            
    if pdf_generated:
        run_state.pdf_report_path = pdf_path
    else:
        print("Warning: Could not generate PDF file; HTML report generated successfully.")
        
    return run_state
