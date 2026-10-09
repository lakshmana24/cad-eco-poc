import json
import pytest

from cad_eco.models import ChangeInstruction
from cad_eco.dependency_engine import analyze_impact
from cad_eco.adapters.freecad_adapter import FreeCADAdapter

@pytest.fixture
def metadata():
    with open("data/metadata.json", "r", encoding="utf-8") as f:
        return json.load(f)

@pytest.fixture
def adapter():
    return FreeCADAdapter()

def test_eco_0001_impact_analysis(metadata, adapter):
    instruction = ChangeInstruction(
        part="Bracket",
        feature="mounting holes",
        parameter="hole_dia",
        from_value=6.0,
        to_value=8.0,
        unit="mm",
        confidence_note="Test impact"
    )
    
    impacts = analyze_impact("Bracket", instruction, metadata, adapter)
    impact_files = {item.file: item for item in impacts}
    
    # 1. Check all expected files appear
    expected_files = [
        "BasePlate.FCStd",
        "Bolt.FCStd",
        "BracketSubAssembly.FCStd",
        "TopLevelProduct.FCStd",
        "Bracket_Drawing.FCStd",
        "SubAssembly_Drawing.FCStd"
    ]
    for ef in expected_files:
        assert ef in impact_files, f"Expected file {ef} missing from impact set."
        
    # 2. Control case check: CoverPlate.FCStd should NOT appear as an independent impact
    assert "CoverPlate.FCStd" not in impact_files, "CoverPlate should not be listed as impacted."
    
    # 3. Check classifications
    assert impact_files["BasePlate.FCStd"].classification == "Group B (Flagged compatibility)"
    assert impact_files["Bolt.FCStd"].classification == "Group B (Flagged compatibility)"
    assert impact_files["BracketSubAssembly.FCStd"].classification == "Group A (Auto-rebuild)"
    assert impact_files["TopLevelProduct.FCStd"].classification == "Group A (Auto-rebuild)"
    assert impact_files["Bracket_Drawing.FCStd"].classification == "Group A (Auto-rebuild)"
    assert impact_files["SubAssembly_Drawing.FCStd"].classification == "Group A (Auto-rebuild)"
