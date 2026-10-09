import os
import json
import hashlib
from typing import Dict, Any, Tuple

from groq import Groq
from dotenv import load_dotenv

from cad_eco.models import ECOInput, ChangeInstruction, ValidationResult
from cad_eco.adapters.base import CADAdapter
from cad_eco.locator import locate_part

load_dotenv()

SYSTEM_PROMPT = """You are an expert engineering change order (ECO) parser for CAD systems.
Your job is to read an ECO title and description, compare against the catalog of parts and features provided, and extract structured parameter change instructions.

You must respond ONLY with a JSON object matching this schema:
{
  "part": "<exact Part ID from catalog>",
  "feature": "<exact feature name from part's features catalog>",
  "parameter": "<exact parameter name from part's features catalog>",
  "from_value": <numeric start value>,
  "to_value": <numeric target value>,
  "unit": "<exact unit string, e.g. mm>",
  "confidence_note": "<short explanation of your interpretation>"
}

Rule: Pick ONLY from the parts, features, and parameters provided in the catalog.
If the ECO description is vague, unquantified, or invalid, or does not clearly specify a numeric change, set part to "UNKNOWN" and explain in confidence_note.
"""

def parse_eco_with_llm(eco: ECOInput, metadata: Dict[str, Any], model_name: str = None) -> Tuple[ChangeInstruction, str, str, str]:
    groq_api_key = os.getenv("GROQ_API_KEY")
    if not groq_api_key:
        raise ValueError("GROQ_API_KEY environment variable is missing.")
        
    model = model_name or os.getenv("GROQ_MODEL", "qwen/qwen3.8-27b")
    client = Groq(api_key=groq_api_key)
    
    # Build simplified catalog for LLM context
    catalog = []
    for p in metadata.get("parts", []):
        catalog.append({
            "id": p["id"],
            "aliases": p.get("aliases", []),
            "features": p.get("features", {}),
            "parameters": p.get("parameters", [])
        })
        
    user_prompt = f"""Catalog of Known Parts & Features:
{json.dumps(catalog, indent=2)}

ECO Information:
Change ID: {eco.change_id}
Title: {eco.title}
Description: {eco.description}
Affected Item: {eco.affected_item}

Extract the structured change instruction matching the JSON schema."""

    prompt_hash = hashlib.sha256((SYSTEM_PROMPT + user_prompt).encode("utf-8")).hexdigest()
    
    # Attempt 1
    raw_response = ""
    for attempt in range(2):
        try:
            completion = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.0,
                response_format={"type": "json_object"}
            )
            raw_response = completion.choices[0].message.content
            parsed_json = json.loads(raw_response)
            instruction = ChangeInstruction(**parsed_json)
            return instruction, model, prompt_hash, raw_response
        except Exception as e:
            if attempt == 1:
                raise RuntimeError(f"LLM Interpretation failed on retry: {e}. Raw response: {raw_response}")
                
    raise RuntimeError("Failed to obtain valid LLM response.")

def validate_instruction(
    instruction: ChangeInstruction,
    eco: ECOInput,
    metadata: Dict[str, Any],
    adapter: CADAdapter,
    cad_dir: str = "data/cad"
) -> ValidationResult:
    errors = []
    
    if instruction.part == "UNKNOWN" or not instruction.part:
        return ValidationResult(
            is_valid=False,
            errors=[f"LLM could not interpret change: {instruction.confidence_note}"],
            instruction=instruction
        )
        
    # 1. Part exists in metadata index
    part_entry = None
    for p in metadata.get("parts", []):
        if p["id"].lower() == instruction.part.lower():
            part_entry = p
            break
            
    if not part_entry:
        errors.append(f"Part '{instruction.part}' does not exist in metadata index.")
        return ValidationResult(is_valid=False, errors=errors, instruction=instruction)
        
    # 2. Cross-check affected_item in ECO matches instruction.part
    if eco.affected_item.lower() != part_entry["id"].lower():
        # Check aliases
        aliases = [a.lower() for a in part_entry.get("aliases", [])]
        if eco.affected_item.lower() not in aliases:
            errors.append(f"ECO affected_item mismatch: ECO specifies '{eco.affected_item}', but instruction targets '{instruction.part}'.")
            
    # 3. Feature belongs to part
    features = part_entry.get("features", {})
    feature_meta = None
    for feat_name, feat_data in features.items():
        if feat_name.lower() == instruction.feature.lower() or feat_data.get("parameter", "").lower() == instruction.parameter.lower():
            feature_meta = feat_data
            break
            
    if not feature_meta:
        errors.append(f"Feature '{instruction.feature}' (parameter '{instruction.parameter}') is not valid for part '{instruction.part}'.")
    else:
        # Check unit
        expected_unit = feature_meta.get("unit", "")
        if expected_unit and instruction.unit.lower() != expected_unit.lower():
            errors.append(f"Unit mismatch: instruction specifies '{instruction.unit}', metadata expects '{expected_unit}'.")
            
        # Check numeric min/max bounds
        min_val = feature_meta.get("min")
        max_val = feature_meta.get("max")
        if min_val is not None and instruction.to_value < min_val:
            errors.append(f"Target value {instruction.to_value} is below allowed minimum {min_val} {instruction.unit}.")
        if max_val is not None and instruction.to_value > max_val:
            errors.append(f"Target value {instruction.to_value} exceeds allowed maximum {max_val} {instruction.unit}.")

    # 4. Numeric check: to_value != from_value
    if instruction.to_value == instruction.from_value:
        errors.append(f"Target value ({instruction.to_value}) is identical to start value ({instruction.from_value}).")
        
    # 5. Parameter allowed for part
    allowed_params = part_entry.get("parameters", [])
    if instruction.parameter not in allowed_params:
        errors.append(f"Parameter '{instruction.parameter}' is not in allowed list for part '{instruction.part}'.")

    # 6. Cross-check CAD file current parameter value equals from_value
    if len(errors) == 0:
        try:
            cad_file = locate_part(part_entry["id"], metadata_path="", cad_dir=cad_dir)
        except Exception as e:
            # If metadata path check fails inside locate_part, build direct path
            filename = part_entry["file"]
            cad_file = os.path.join(cad_dir, filename)
            
        try:
            current_cad_val = adapter.read_parameter(cad_file, instruction.parameter)
            if abs(current_cad_val - instruction.from_value) > 1e-3:
                errors.append(f"CAD Discrepancy: Current value in {os.path.basename(cad_file)} is {current_cad_val} {instruction.unit}, but ECO instruction specifies from_value={instruction.from_value} {instruction.unit}.")
        except Exception as e:
            errors.append(f"Failed to read CAD parameter from {cad_file}: {e}")

    is_valid = len(errors) == 0
    ai_summary = None
    if is_valid:
        ai_summary = (
            f"[AI-written summary; figures come from the tables below] "
            f"The engineering change order '{eco.title}' ({eco.change_id}) requests a parametric modification to the "
            f"{instruction.part} ({instruction.feature}). The parameter '{instruction.parameter}' will be changed "
            f"from {instruction.from_value} {instruction.unit} to {instruction.to_value} {instruction.unit}. "
            f"Confidence note: {instruction.confidence_note}"
        )
        
    return ValidationResult(
        is_valid=is_valid,
        errors=errors,
        instruction=instruction,
        ai_summary=ai_summary
    )
