import sys
import os
import argparse

# Add repo root to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from cad_eco.pipeline import execute_pipeline
from cad_eco.review import submit_review_decision
from scripts.reset_samples import reset_samples

def main():
    parser = argparse.ArgumentParser(description="Headless CLI Runner for CAD ECO Automation Pipeline")
    parser.add_argument("eco_id", help="ECO Change ID, e.g. ECO-0001")
    parser.add_argument("--operator", default="CLI_Operator", help="Operator identity")
    parser.add_argument("--reviewer", default="CLI_Reviewer", help="Reviewer identity")
    parser.add_argument("--decision", choices=["approve", "reject"], default="approve", help="Review decision")
    parser.add_argument("--comment", default="Headless CLI execution", help="Reviewer comment")
    parser.add_argument("--reset", action="store_true", help="Reset CAD sample dataset before running")
    
    args = parser.parse_args()
    
    if args.reset:
        reset_samples()
        
    print(f"Starting pipeline execution for {args.eco_id} (Operator: {args.operator})...")
    state = execute_pipeline(args.eco_id, args.operator)
    
    if state.status == "FAILED":
        print(f"Pipeline Execution FAILED: {state.error_message}")
        sys.exit(1)
        
    print(f"Pipeline completed steps 1-7. Current status: {state.status}")
    print(f"Submitting review decision '{args.decision}' by {args.reviewer}...")
    
    final_state = submit_review_decision(
        state,
        decision=args.decision,
        reviewer_name=args.reviewer,
        comment=args.comment,
        confirm_errors=True
    )
    
    print("\n================ CLI RUN RESULT ================")
    print(f"Run ID: {final_state.run_id}")
    print(f"ECO ID: {final_state.change_id}")
    print(f"Final Status: {final_state.status}")
    print(f"PDF Report Path: {final_state.pdf_report_path}")
    print(f"HTML Report Path: {final_state.html_report_path}")
    print(f"Reviewer Comment: {final_state.reviewer_comment}")
    print("================================================")

if __name__ == "__main__":
    main()
