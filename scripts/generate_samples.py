import os
import sys
import json

import FreeCAD
import Part
import Spreadsheet

CAD_DIR = os.path.abspath(os.path.join(os.getcwd(), "data", "cad"))
META_FILE = os.path.abspath(os.path.join(os.getcwd(), "data", "metadata.json"))

os.makedirs(CAD_DIR, exist_ok=True)

def create_bracket():
    path = os.path.join(CAD_DIR, "Bracket.FCStd")
    doc = FreeCAD.newDocument("Bracket")
    
    sheet = doc.addObject("Spreadsheet::Sheet", "Params")
    sheet.set("A1", "hole_dia")
    sheet.set("B1", "6")
    sheet.setAlias("B1", "hole_dia")
    sheet.set("A2", "length")
    sheet.set("B2", "60")
    sheet.setAlias("B2", "length")
    sheet.set("A3", "width")
    sheet.set("B3", "40")
    sheet.setAlias("B3", "width")
    sheet.set("A4", "thickness")
    sheet.set("B4", "5")
    sheet.setAlias("B4", "thickness")
    doc.recompute()
    
    box = doc.addObject("Part::Box", "PlateBox")
    box.setExpression("Length", "Params.length")
    box.setExpression("Width", "Params.width")
    box.setExpression("Height", "Params.thickness")
    
    hole1 = doc.addObject("Part::Cylinder", "Hole1")
    hole1.setExpression("Radius", "Params.hole_dia / 2")
    hole1.Height = 20
    hole1.Placement.Base = FreeCAD.Vector(15, 20, -5)
    
    hole2 = doc.addObject("Part::Cylinder", "Hole2")
    hole2.setExpression("Radius", "Params.hole_dia / 2")
    hole2.Height = 20
    hole2.Placement.Base = FreeCAD.Vector(45, 20, -5)
    
    fuse_holes = doc.addObject("Part::MultiFuse", "HolesFuse")
    fuse_holes.Shapes = [hole1, hole2]
    
    bracket_shape = doc.addObject("Part::Cut", "BracketShape")
    bracket_shape.Base = box
    bracket_shape.Tool = fuse_holes
    
    doc.recompute()
    doc.saveAs(path)
    print(f"Created {path}")
    return path

def create_base_plate():
    path = os.path.join(CAD_DIR, "BasePlate.FCStd")
    doc = FreeCAD.newDocument("BasePlate")
    
    sheet = doc.addObject("Spreadsheet::Sheet", "Params")
    sheet.set("A1", "hole_dia")
    sheet.set("B1", "6")
    sheet.setAlias("B1", "hole_dia")
    sheet.set("A2", "hole_spacing")
    sheet.set("B2", "30")
    sheet.setAlias("B2", "hole_spacing")
    doc.recompute()
    
    box = doc.addObject("Part::Box", "PlateBox")
    box.Length = 100
    box.Width = 60
    box.Height = 10
    
    hole1 = doc.addObject("Part::Cylinder", "Hole1")
    hole1.setExpression("Radius", "Params.hole_dia / 2")
    hole1.Height = 30
    hole1.Placement.Base = FreeCAD.Vector(35, 30, -5)
    
    hole2 = doc.addObject("Part::Cylinder", "Hole2")
    hole2.setExpression("Radius", "Params.hole_dia / 2")
    hole2.Height = 30
    hole2.Placement.Base = FreeCAD.Vector(65, 30, -5)
    
    fuse_holes = doc.addObject("Part::MultiFuse", "HolesFuse")
    fuse_holes.Shapes = [hole1, hole2]
    
    base_shape = doc.addObject("Part::Cut", "BasePlateShape")
    base_shape.Base = box
    base_shape.Tool = fuse_holes
    
    doc.recompute()
    doc.saveAs(path)
    print(f"Created {path}")
    return path

def create_bolt():
    path = os.path.join(CAD_DIR, "Bolt.FCStd")
    doc = FreeCAD.newDocument("Bolt")
    
    sheet = doc.addObject("Spreadsheet::Sheet", "Params")
    sheet.set("A1", "shank_dia")
    sheet.set("B1", "6")
    sheet.setAlias("B1", "shank_dia")
    doc.recompute()
    
    head = doc.addObject("Part::Cylinder", "Head")
    head.Radius = 6
    head.Height = 4
    
    shank = doc.addObject("Part::Cylinder", "Shank")
    shank.setExpression("Radius", "Params.shank_dia / 2")
    shank.Height = 25
    shank.Placement.Base = FreeCAD.Vector(0, 0, -25)
    
    bolt_shape = doc.addObject("Part::MultiFuse", "BoltShape")
    bolt_shape.Shapes = [head, shank]
    
    doc.recompute()
    doc.saveAs(path)
    print(f"Created {path}")
    return path

def create_cover_plate():
    path = os.path.join(CAD_DIR, "CoverPlate.FCStd")
    doc = FreeCAD.newDocument("CoverPlate")
    
    box = doc.addObject("Part::Box", "CoverShape")
    box.Length = 120
    box.Width = 80
    box.Height = 3
    
    doc.recompute()
    doc.saveAs(path)
    print(f"Created {path}")
    return path

def create_bracket_sub_assembly(bracket_path, base_path, bolt_path):
    path = os.path.join(CAD_DIR, "BracketSubAssembly.FCStd")
    
    doc_b = FreeCAD.openDocument(bracket_path)
    doc_base = FreeCAD.openDocument(base_path)
    doc_bolt = FreeCAD.openDocument(bolt_path)
    
    asm_doc = FreeCAD.newDocument("BracketSubAssembly")
    asm_doc.saveAs(path)
    
    link_b = asm_doc.addObject("App::Link", "Link_Bracket")
    link_b.LinkedObject = doc_b.BracketShape
    
    link_base = asm_doc.addObject("App::Link", "Link_BasePlate")
    link_base.LinkedObject = doc_base.BasePlateShape
    link_base.Placement.Base = FreeCAD.Vector(0, 0, -10)
    
    link_bolt1 = asm_doc.addObject("App::Link", "Link_Bolt1")
    link_bolt1.LinkedObject = doc_bolt.BoltShape
    link_bolt1.Placement.Base = FreeCAD.Vector(15, 20, 5)
    
    link_bolt2 = asm_doc.addObject("App::Link", "Link_Bolt2")
    link_bolt2.LinkedObject = doc_bolt.BoltShape
    link_bolt2.Placement.Base = FreeCAD.Vector(45, 20, 5)
    
    asm_doc.recompute()
    asm_doc.save()
    print(f"Created {path}")
    return path

def create_top_level_product(sub_asm_path, cover_path):
    path = os.path.join(CAD_DIR, "TopLevelProduct.FCStd")
    
    doc_sub = FreeCAD.openDocument(sub_asm_path)
    doc_cover = FreeCAD.openDocument(cover_path)
    
    top_doc = FreeCAD.newDocument("TopLevelProduct")
    top_doc.saveAs(path)
    
    link_sub = top_doc.addObject("App::Link", "Link_BracketSubAssembly")
    link_sub.LinkedObject = doc_sub.Link_Bracket
    
    link_cover = top_doc.addObject("App::Link", "Link_CoverPlate")
    link_cover.LinkedObject = doc_cover.CoverShape
    link_cover.Placement.Base = FreeCAD.Vector(0, 0, 15)
    
    top_doc.recompute()
    top_doc.save()
    print(f"Created {path}")
    return path

def create_bracket_drawing(bracket_path):
    path = os.path.join(CAD_DIR, "Bracket_Drawing.FCStd")
    doc_b = FreeCAD.openDocument(bracket_path)
    
    drw_doc = FreeCAD.newDocument("Bracket_Drawing")
    drw_doc.saveAs(path)
    
    link = drw_doc.addObject("App::Link", "LinkedSource")
    link.LinkedObject = doc_b.BracketShape
    
    try:
        import TechDraw
        page = drw_doc.addObject("TechDraw::DrawPage", "Page")
        template = drw_doc.addObject("TechDraw::DrawSVGTemplate", "Template")
        res_dir = FreeCAD.getResourceDir()
        tmpl_path = os.path.join(res_dir, "Mod", "TechDraw", "Templates", "A4_LandscapeTD.svg")
        if os.path.exists(tmpl_path):
            template.Template = tmpl_path
        page.Template = template
        
        view = drw_doc.addObject("TechDraw::DrawViewPart", "BracketView")
        view.Source = link
        page.addView(view)
        print("Created TechDraw page for Bracket using App::Link source")
    except Exception as e:
        print(f"TechDraw headless notice: {e}")
    
    drw_doc.recompute()
    drw_doc.save()
    print(f"Created {path}")
    return path

def create_subassembly_drawing(sub_asm_path):
    path = os.path.join(CAD_DIR, "SubAssembly_Drawing.FCStd")
    doc_sub = FreeCAD.openDocument(sub_asm_path)
    
    drw_doc = FreeCAD.newDocument("SubAssembly_Drawing")
    drw_doc.saveAs(path)
    
    link = drw_doc.addObject("App::Link", "LinkedSource")
    link.LinkedObject = doc_sub.Link_Bracket
    
    try:
        import TechDraw
        page = drw_doc.addObject("TechDraw::DrawPage", "Page")
        template = drw_doc.addObject("TechDraw::DrawSVGTemplate", "Template")
        res_dir = FreeCAD.getResourceDir()
        tmpl_path = os.path.join(res_dir, "Mod", "TechDraw", "Templates", "A4_LandscapeTD.svg")
        if os.path.exists(tmpl_path):
            template.Template = tmpl_path
        page.Template = template
        
        view = drw_doc.addObject("TechDraw::DrawViewPart", "SubAssemblyView")
        view.Source = link
        page.addView(view)
        print("Created TechDraw page for SubAssembly using App::Link source")
    except Exception as e:
        print(f"TechDraw headless notice: {e}")
        
    drw_doc.recompute()
    drw_doc.save()
    print(f"Created {path}")
    return path

def write_metadata():
    metadata = {
        "parts": [
            {
                "id": "Bracket",
                "file": "Bracket.FCStd",
                "type": "part",
                "aliases": ["bracket", "mounting bracket", "support bracket"],
                "features": {
                    "mounting holes": {"parameter": "hole_dia", "unit": "mm", "min": 2, "max": 30},
                    "length": {"parameter": "length", "unit": "mm", "min": 10, "max": 500},
                    "width": {"parameter": "width", "unit": "mm", "min": 10, "max": 500},
                    "thickness": {"parameter": "thickness", "unit": "mm", "min": 1, "max": 50}
                },
                "parameters": ["hole_dia", "length", "width", "thickness"]
            },
            {
                "id": "BasePlate",
                "file": "BasePlate.FCStd",
                "type": "part",
                "aliases": ["base plate", "baseplate", "mounting base"],
                "features": {
                    "mounting holes": {"parameter": "hole_dia", "unit": "mm", "min": 2, "max": 30},
                    "hole spacing": {"parameter": "hole_spacing", "unit": "mm", "min": 5, "max": 500}
                },
                "parameters": ["hole_dia", "hole_spacing"]
            },
            {
                "id": "Bolt",
                "file": "Bolt.FCStd",
                "type": "part",
                "aliases": ["bolt", "fastener", "screw", "m6 bolt"],
                "features": {
                    "shank diameter": {"parameter": "shank_dia", "unit": "mm", "min": 2, "max": 30}
                },
                "parameters": ["shank_dia"]
            },
            {
                "id": "CoverPlate",
                "file": "CoverPlate.FCStd",
                "type": "part",
                "aliases": ["cover plate", "cover"],
                "features": {},
                "parameters": []
            },
            {
                "id": "BracketSubAssembly",
                "file": "BracketSubAssembly.FCStd",
                "type": "assembly",
                "aliases": ["bracket subassembly", "subassembly"],
                "features": {},
                "parameters": []
            },
            {
                "id": "TopLevelProduct",
                "file": "TopLevelProduct.FCStd",
                "type": "assembly",
                "aliases": ["top level product", "main assembly"],
                "features": {},
                "parameters": []
            },
            {
                "id": "Bracket_Drawing",
                "file": "Bracket_Drawing.FCStd",
                "type": "drawing",
                "aliases": ["bracket drawing"],
                "features": {},
                "parameters": []
            },
            {
                "id": "SubAssembly_Drawing",
                "file": "SubAssembly_Drawing.FCStd",
                "type": "drawing",
                "aliases": ["subassembly drawing"],
                "features": {},
                "parameters": []
            }
        ],
        "rules": [
            {
                "id": "R1",
                "when_changed": {"part": "Bracket", "parameter": "hole_dia"},
                "flag": {
                    "part": "BasePlate",
                    "parameter": "hole_dia",
                    "message": "Base plate holes may need to grow to match the bracket hole diameter."
                }
            },
            {
                "id": "R2",
                "when_changed": {"part": "Bracket", "parameter": "hole_dia"},
                "check": {
                    "part": "Bolt",
                    "parameter": "shank_dia",
                    "relation": "fits_hole",
                    "message": "Bolt spec should change (e.g. M6 -> M8) to match the new hole size."
                }
            }
        ],
        "reference_policy": {
            "auto_rebuild_types": ["assembly", "drawing"]
        }
    }
    
    with open(META_FILE, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)
    print(f"Created metadata at {META_FILE}")

def main():
    print("Generating sample CAD models...")
    p_b = create_bracket()
    p_base = create_base_plate()
    p_bolt = create_bolt()
    p_cover = create_cover_plate()
    
    p_sub = create_bracket_sub_assembly(p_b, p_base, p_bolt)
    p_top = create_top_level_product(p_sub, p_cover)
    
    create_bracket_drawing(p_b)
    create_subassembly_drawing(p_sub)
    
    write_metadata()
    print("Sample generation complete!")

if __name__ == "__main__":
    main()
