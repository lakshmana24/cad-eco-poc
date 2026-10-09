import os
import sys
import json
import zipfile
import xml.etree.ElementTree as ET

import FreeCAD
import Part

def read_parameter(file_path, parameter_name):
    doc = FreeCAD.openDocument(file_path)
    sheet = doc.getObject("Params")
    if not sheet:
        # Fallback search for any Spreadsheet::Sheet
        for obj in doc.Objects:
            if obj.isDerivedFrom("Spreadsheet::Sheet"):
                sheet = obj
                break
    if not sheet:
        raise ValueError(f"No Spreadsheet object found in {file_path}")
        
    val = float(sheet.get(parameter_name))
    FreeCAD.closeDocument(doc.Name)
    return {"parameter": parameter_name, "value": val}

def set_parameter(file_path, parameter_name, value):
    doc = FreeCAD.openDocument(file_path)
    sheet = doc.getObject("Params")
    if not sheet:
        for obj in doc.Objects:
            if obj.isDerivedFrom("Spreadsheet::Sheet"):
                sheet = obj
                break
    if not sheet:
        raise ValueError(f"No Spreadsheet object found in {file_path}")
        
    old_val = float(sheet.get(parameter_name))
    
    # Try setting by alias or cell location
    found_cell = None
    # Scan cells A1:A10 to match alias name to B1:B10
    for row in range(1, 10):
        cell_a = f"A{row}"
        cell_b = f"B{row}"
        a_val = str(sheet.get(cell_a) or "").strip()
        if a_val == parameter_name:
            found_cell = cell_b
            break
            
    if found_cell:
        sheet.set(found_cell, str(value))
    else:
        # Try setting directly on alias
        sheet.set(parameter_name, str(value))
        
    doc.recompute()
    
    errors = []
    for obj in doc.Objects:
        if hasattr(obj, "State") and "Invalid" in str(obj.State):
            errors.append(f"Object {obj.Name} is invalid: {obj.State}")
            
    volume = 0.0
    bbox_list = []
    main_shape_obj = None
    for obj in doc.Objects:
        if hasattr(obj, "Shape") and obj.Shape and not obj.Shape.isNull():
            if obj.Shape.Volume > volume:
                volume = obj.Shape.Volume
                main_shape_obj = obj
                
    if main_shape_obj:
        b = main_shape_obj.Shape.BoundBox
        bbox_list = [b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax]
        
    doc.save()
    new_val = float(sheet.get(parameter_name))
    FreeCAD.closeDocument(doc.Name)
    
    return {
        "before": old_val,
        "after": new_val,
        "recompute_ok": len(errors) == 0,
        "errors": errors,
        "volume": volume,
        "bbox": bbox_list
    }

def rebuild(file_path):
    doc = FreeCAD.openDocument(file_path)
    doc.recompute()
    
    errors = []
    for obj in doc.Objects:
        if hasattr(obj, "State") and "Invalid" in str(obj.State):
            errors.append(f"Object {obj.Name} is invalid: {obj.State}")
            
    doc.save()
    FreeCAD.closeDocument(doc.Name)
    return {"recompute_ok": len(errors) == 0, "errors": errors}

def get_xml_references(fcstd_path):
    refs = set()
    try:
        with zipfile.ZipFile(fcstd_path, 'r') as z:
            if "Document.xml" in z.namelist():
                xml_data = z.read("Document.xml")
                root = ET.fromstring(xml_data)
                for elem in root.iter():
                    for attr_name, attr_val in elem.attrib.items():
                        if attr_val.endswith(".FCStd") and attr_val != os.path.basename(fcstd_path):
                            refs.add(attr_val)
                        elif "file" in attr_name.lower() and attr_val.endswith(".FCStd"):
                            refs.add(attr_val)
    except Exception as e:
        pass
    return refs

def get_references(file_path):
    doc = FreeCAD.openDocument(file_path)
    api_refs = set()
    
    for obj in doc.Objects:
        if hasattr(obj, "LinkedObject") and obj.LinkedObject:
            linked_doc = obj.LinkedObject.Document
            if linked_doc and linked_doc.Name != doc.Name:
                api_refs.add(linked_doc.Name + ".FCStd")
        if hasattr(obj, "Source") and obj.Source:
            sources = obj.Source if isinstance(obj.Source, list) else [obj.Source]
            for src in sources:
                if hasattr(src, "Document") and src.Document and src.Document.Name != doc.Name:
                    api_refs.add(src.Document.Name + ".FCStd")
                    
    xml_refs = get_xml_references(file_path)
    combined = sorted(list(api_refs.union(xml_refs)))
    FreeCAD.closeDocument(doc.Name)
    
    return {
        "references": combined,
        "api_refs": sorted(list(api_refs)),
        "xml_refs": sorted(list(xml_refs))
    }

def export_preview(file_path, out_png_path):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection
    import numpy as np
    import Part
    import MeshPart
    
    doc = FreeCAD.openDocument(file_path)
    
    # In FreeCAD CSG/feature trees, intermediate shapes (such as uncut base boxes,
    # hole cylinders, and cutter fuses) are inputs to downstream features (InList).
    # The true finished part shape(s) are root objects that no other shape consumes.
    candidate_objs = []
    for obj in doc.Objects:
        if hasattr(obj, "Shape") and obj.Shape and not obj.Shape.isNull():
            dependents = [x for x in obj.InList if hasattr(x, "Shape") and x.Shape and not x.Shape.isNull()]
            if len(dependents) == 0:
                candidate_objs.append(obj)
                
    if not candidate_objs:
        candidate_objs = [obj for obj in doc.Objects if hasattr(obj, "Shape") and obj.Shape and not obj.Shape.isNull()]
        
    if not candidate_objs:
        FreeCAD.closeDocument(doc.Name)
        raise ValueError(f"No non-null shape found in {file_path}")
        
    shapes = [o.Shape for o in candidate_objs]
    if len(shapes) > 1:
        main_shape = Part.makeCompound(shapes)
    else:
        main_shape = shapes[0]

    # Export STL for interactive WebGL/Three.js viewer in the UI
    out_stl_path = os.path.splitext(out_png_path)[0] + ".stl"
    os.makedirs(os.path.dirname(out_stl_path), exist_ok=True)
    try:
        mesh = MeshPart.meshFromShape(Shape=main_shape, LinearDeflection=0.08, AngularDeflection=0.15)
        mesh.write(out_stl_path)
    except Exception as e:
        print(f"Warning: Failed to export STL: {e}", file=sys.stderr)
        
    verts, faces = main_shape.tessellate(0.08)
    verts = np.array(verts)
    
    bbox = main_shape.BoundBox
    align_upright = (bbox.XLength > bbox.ZLength * 2.5)
    
    if align_upright:
        disp_verts = np.zeros_like(verts)
        disp_verts[:, 0] = verts[:, 1]  # Y -> X
        disp_verts[:, 1] = verts[:, 2]  # Z -> Y
        disp_verts[:, 2] = verts[:, 0]  # X -> Z (upright)
    else:
        disp_verts = verts
        
    # FreeCAD directional shading
    light_dir = np.array([0.45, -0.5, 0.75])
    light_dir = light_dir / np.linalg.norm(light_dir)
    
    base_color = np.array([0.76, 0.80, 0.85])  # FreeCAD classic metallic silver-grey
    
    face_colors = []
    polys = []
    for face in faces:
        p0 = disp_verts[face[0]]
        p1 = disp_verts[face[1]]
        p2 = disp_verts[face[2]]
        polys.append([p0, p1, p2])
        
        normal = np.cross(p1 - p0, p2 - p0)
        norm = np.linalg.norm(normal)
        normal = normal / norm if norm > 1e-6 else np.array([0, 0, 1])
        
        diffuse = max(0.0, np.dot(normal, light_dir))
        intensity = 0.52 + 0.48 * diffuse
        col = np.clip(base_color * intensity, 0, 1)
        face_colors.append((col[0], col[1], col[2], 1.0))
        
    fig = plt.figure(figsize=(6, 6), dpi=180, facecolor='#ffffff')
    ax = fig.add_subplot(111, projection='3d')
    ax.set_facecolor('#ffffff')
    
    # Shaded CAD solid surface (matching face and edge colors eliminates triangle seam artifacts)
    collection = Poly3DCollection(polys, facecolors=face_colors, edgecolors=face_colors, linewidths=0.2, shade=False)
    ax.add_collection3d(collection)
    
    # Real CAD feature boundary edges (clean dark slate/black lines)
    for edge in main_shape.Edges:
        try:
            pts = edge.discretize(Number=max(25, int(edge.Length * 3)))
            if align_upright:
                xs = [p.y for p in pts]
                ys = [p.z for p in pts]
                zs = [p.x for p in pts]
            else:
                xs = [p.x for p in pts]
                ys = [p.y for p in pts]
                zs = [p.z for p in pts]
            ax.plot(xs, ys, zs, color='#1e2329', linewidth=1.3, zorder=10)
        except Exception:
            pass
            
    min_c = np.min(disp_verts, axis=0)
    max_c = np.max(disp_verts, axis=0)
    mid = (min_c + max_c) * 0.5
    span = np.max(max_c - min_c) * 0.55
    
    ax.set_xlim(mid[0] - span, mid[0] + span)
    ax.set_ylim(mid[1] - span, mid[1] + span)
    ax.set_zlim(mid[2] - span, mid[2] + span)
    
    # Remove axis cage and grids for clean CAD viewport appearance
    ax.set_axis_off()
    ax.view_init(elev=20, azim=42 if align_upright else -55)
    
    plt.tight_layout()
    os.makedirs(os.path.dirname(out_png_path), exist_ok=True)
    plt.savefig(out_png_path, facecolor='#ffffff', bbox_inches='tight')
    plt.close(fig)
    
    FreeCAD.closeDocument(doc.Name)
    return {
        "out_png_path": out_png_path,
        "out_stl_path": out_stl_path,
        "volume": main_shape.Volume,
        "bbox": [bbox.XMin, bbox.YMin, bbox.ZMin, bbox.XMax, bbox.YMax, bbox.ZMax]
    }

def main():
    if len(sys.argv) < 2:
        print(json.dumps({"error": "No payload argument provided"}))
        sys.exit(1)
        
    payload_path = sys.argv[1]
    with open(payload_path, "r", encoding="utf-8") as f:
        req = json.load(f)
        
    action = req.get("action")
    try:
        if action == "read_parameter":
            res = read_parameter(req["file_path"], req["parameter_name"])
        elif action == "set_parameter":
            res = set_parameter(req["file_path"], req["parameter_name"], req["value"])
        elif action == "rebuild":
            res = rebuild(req["file_path"])
        elif action == "get_references":
            res = get_references(req["file_path"])
        elif action == "export_preview":
            res = export_preview(req["file_path"], req["out_png_path"])
        else:
            res = {"error": f"Unknown action: {action}"}
            
        print("WORKER_RESULT_START")
        print(json.dumps(res))
        print("WORKER_RESULT_END")
    except Exception as e:
        print("WORKER_RESULT_START")
        print(json.dumps({"error": str(e)}))
        print("WORKER_RESULT_END")
        sys.exit(1)

if __name__ == "__main__":
    main()
