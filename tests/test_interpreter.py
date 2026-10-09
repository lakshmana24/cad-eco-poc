import os
import json
import pytest

from cad_eco.models import ECOInput, ChangeInstruction
from cad_eco.interpreter import validate_instruction
from cad_eco.adapters.freecad_adapter import FreeCADAdapter

@pytest.fixture
def metadata():
    with open("data/metadata.json", "r", encoding="utf-8") as f:
        return json.load(f)

@pytest.fixture
def adapter():
    return FreeCADAdapter()

def test_valid_instruction_validation(metadata, adapter):
    eco = ECOInput(
        change_id="ECO-0001",
        title="Increase bracket mounting holes",
        description="Mounting holes from 6 mm to 8 mm",
        affected_item="Bracket",
        requested_by="Engineering"
    )
    instruction = ChangeInstruction(
        part="Bracket",
        feature="mounting holes",
        parameter="hole_dia",
        from_value=6.0,
        to_value=8.0,
        unit="mm",
        confidence_note="Valid change"
    )
    res = validate_instruction(instruction, eco, metadata, adapter)
    assert res.is_valid is True
    assert len(res.errors) == 0

def test_mismatched_affected_item_validation(metadata, adapter):
    eco = ECOInput(
        change_id="ECO-0004",
        title="Modify hole size",
        description="Bracket holes from 6 to 8",
        affected_item="BasePlate",
        requested_by="Quality"
    )
    instruction = ChangeInstruction(
        part="Bracket",
        feature="mounting holes",
        parameter="hole_dia",
        from_value=6.0,
        to_value=8.0,
        unit="mm",
        confidence_note="Mismatched item"
    )
    res = validate_instruction(instruction, eco, metadata, adapter)
    assert res.is_valid is False
    assert any("affected_item mismatch" in e for e in res.errors)

def test_vague_instruction_validation(metadata, adapter):
    eco = ECOInput(
        change_id="ECO-0003",
        title="Improve bracket",
        description="Make it better",
        affected_item="Bracket",
        requested_by="PM"
    )
    instruction = ChangeInstruction(
        part="UNKNOWN",
        feature="none",
        parameter="none",
        from_value=0.0,
        to_value=0.0,
        unit="mm",
        confidence_note="Could not interpret vague ECO"
    )
    res = validate_instruction(instruction, eco, metadata, adapter)
    assert res.is_valid is False
    assert any("could not interpret" in e.lower() for e in res.errors)
