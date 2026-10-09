import os
import FreeCAD
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

CAD_DIR = os.path.abspath(os.path.join(os.getcwd(), "data", "cad"))
OUT_PNG = os.path.abspath(os.path.join(os.getcwd(), "output", "bracket_preview.png"))
os.makedirs(os.path.dirname(OUT_PNG), exist_ok=True)

doc = FreeCAD.openDocument(os.path.join(CAD_DIR, "Bracket.FCStd"))
shape = doc.BracketShape.Shape

# Tessellate shape
verts, faces = shape.tessellate(0.1)

fig = plt.figure(figsize=(6, 5), dpi=150)
ax = fig.add_subplot(111, projection='3d')

# Convert faces to 3D polygons
polys = []
for face in faces:
    poly = [verts[idx] for idx in face]
    polys.append(poly)

collection = Poly3DCollection(polys, facecolors='#2b5c8f', edgecolors='#1a3654', alpha=0.9, linewidths=0.3)
ax.add_collection3d(collection)

# Set axes limits based on bbox
bbox = shape.BoundBox
ax.set_xlim(bbox.XMin - 5, bbox.XMax + 5)
ax.set_ylim(bbox.YMin - 5, bbox.YMax + 5)
ax.set_zlim(bbox.ZMin - 5, bbox.ZMax + 5)

ax.set_xlabel('X (mm)')
ax.set_ylabel('Y (mm)')
ax.set_zlabel('Z (mm)')
ax.view_init(elev=30, azim=45)
plt.title('Bracket CAD Model (Tessellated Preview)', fontsize=10)
plt.tight_layout()
plt.savefig(OUT_PNG)
print(f"Rendered preview image to {OUT_PNG}")
