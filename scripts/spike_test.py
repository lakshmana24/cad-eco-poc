import os
import sys
import zipfile
import xml.etree.ElementTree as ET
import FreeCAD

CAD_DIR = os.path.abspath(os.path.join(os.getcwd(), "data", "cad"))

def test_a_parametric_change():
    print("\n--- Spike Test (a): Parametric Edit on Bracket.FCStd ---")
    bracket_path = os.path.join(CAD_DIR, "Bracket.FCStd")
    doc = FreeCAD.openDocument(bracket_path)
    
    # Locate spreadsheet Params
    sheet = doc.getObject("Params")
    old_val = sheet.get("hole_dia")
    print(f"Original hole_dia in spreadsheet: {old_val}")
    
    # Set hole_dia 6 -> 8
    sheet.set("B1", "8")
    doc.recompute()
    
    # Verify recompute health
    errors = []
    for obj in doc.Objects:
        if hasattr(obj, "State") and "Invalid" in str(obj.State):
            errors.append(f"Object {obj.Name} is in invalid state: {obj.State}")
            
    new_val = sheet.get("hole_dia")
    doc.save()
    FreeCAD.closeDocument(doc.Name)
    print(f"Updated hole_dia: {new_val}, Recompute errors: {errors}")
    return old_val == 6.0 and new_val == 8.0 and len(errors) == 0

def get_xml_references(fcstd_path):
    refs = set()
    try:
        with zipfile.ZipFile(fcstd_path, 'r') as z:
            if "Document.xml" in z.namelist():
                xml_data = z.read("Document.xml")
                root = ET.fromstring(xml_data)
                for elem in root.iter():
                    # Look for file attribute or link targets
                    for attr_name, attr_val in elem.attrib.items():
                        if attr_val.endswith(".FCStd") and attr_val != os.path.basename(fcstd_path):
                            refs.add(attr_val)
                        elif "file" in attr_name.lower() and attr_val.endswith(".FCStd"):
                            refs.add(attr_val)
    except Exception as e:
        print(f"ZIP XML parse notice for {fcstd_path}: {e}")
    return refs

def test_b_reference_discovery():
    print("\n--- Spike Test (b): Dependency Discovery ---")
    files = [f for f in os.listdir(CAD_DIR) if f.endswith(".FCStd")]
    discovery_results = {}
    
    for filename in files:
        filepath = os.path.join(CAD_DIR, filename)
        doc = FreeCAD.openDocument(filepath)
        api_refs = set()
        
        for obj in doc.Objects:
            # Check App::Link
            if hasattr(obj, "LinkedObject") and obj.LinkedObject:
                linked_doc = obj.LinkedObject.Document
                if linked_doc and linked_doc.Name != doc.Name:
                    api_refs.add(linked_doc.Name + ".FCStd")
            # Check TechDraw views
            if hasattr(obj, "Source") and obj.Source:
                if isinstance(obj.Source, list):
                    for src in obj.Source:
                        if hasattr(src, "Document") and src.Document and src.Document.Name != doc.Name:
                            api_refs.add(src.Document.Name + ".FCStd")
                elif hasattr(obj.Source, "Document") and obj.Source.Document and obj.Source.Document.Name != doc.Name:
                    api_refs.add(obj.Source.Document.Name + ".FCStd")
                    
        xml_refs = get_xml_references(filepath)
        combined = api_refs.union(xml_refs)
        discovery_results[filename] = sorted(list(combined))
        print(f"File '{filename}' references -> API: {sorted(list(api_refs))}, XML: {sorted(list(xml_refs))}, Combined: {sorted(list(combined))}")
        FreeCAD.closeDocument(doc.Name)
        
    return discovery_results

def test_c_rebuild():
    print("\n--- Spike Test (c): Downstream Rebuild ---")
    to_rebuild = ["BracketSubAssembly.FCStd", "TopLevelProduct.FCStd", "Bracket_Drawing.FCStd", "SubAssembly_Drawing.FCStd"]
    rebuild_results = {}
    
    for filename in to_rebuild:
        filepath = os.path.join(CAD_DIR, filename)
        doc = FreeCAD.openDocument(filepath)
        doc.recompute()
        
        errors = []
        for obj in doc.Objects:
            if hasattr(obj, "State") and "Invalid" in str(obj.State):
                errors.append(f"{obj.Name}: {obj.State}")
                
        doc.save()
        FreeCAD.closeDocument(doc.Name)
        rebuild_results[filename] = "OK" if len(errors) == 0 else f"ERRORS: {errors}"
        print(f"Rebuilt '{filename}': {rebuild_results[filename]}")
        
    return rebuild_results

def main():
    print("Executing Phase 1 Feasibility Spike Tests...")
    pass_a = test_a_parametric_change()
    refs = test_b_reference_discovery()
    rebuilds = test_c_rebuild()
    
    summary = {
        "item_a_parametric_edit_pass": pass_a,
        "item_b_discovered_references": refs,
        "item_c_rebuild_results": rebuilds
    }
    print("\n================ SPIKE SUMMARY ================")
    import json
    print(json.dumps(summary, indent=2))
    print("===============================================")

if __name__ == "__main__":
    main()
