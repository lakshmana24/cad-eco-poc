import os
import base64
import streamlit as st
import streamlit.components.v1 as components

def get_cad_viewer_html(stl_path: str, title: str = "CAD Model", height: int = 400) -> str:
    """
    Generates a standalone WebGL 3D viewer HTML embedding the binary STL model
    with FreeCAD-styled materials (metallic grey + black feature boundary lines + orbit controls).
    """
    if not os.path.exists(stl_path):
        return ""
        
    with open(stl_path, "rb") as f:
        stl_b64 = base64.b64encode(f.read()).decode("utf-8")
        
    html = f"""
    <!DOCTYPE html>
    <html>
    <head>
      <meta charset="utf-8">
      <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{
          background: #f8fafc;
          font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
          overflow: hidden;
          width: 100vw;
          height: {height}px;
          border-radius: 8px;
          border: 1px solid #e2e8f0;
          position: relative;
        }}
        #viewport {{ width: 100%; height: 100%; }}
        .header-bar {{
          position: absolute;
          top: 10px;
          left: 12px;
          z-index: 10;
          display: flex;
          align-items: center;
          gap: 8px;
        }}
        .title-badge {{
          background: rgba(255, 255, 255, 0.92);
          border: 1px solid #cbd5e1;
          padding: 4px 10px;
          border-radius: 5px;
          font-size: 11px;
          font-weight: 600;
          color: #1e293b;
          box-shadow: 0 1px 3px rgba(0,0,0,0.06);
        }}
        .toolbar {{
          position: absolute;
          top: 10px;
          right: 12px;
          z-index: 10;
          display: flex;
          gap: 5px;
        }}
        .tool-btn {{
          background: rgba(255, 255, 255, 0.95);
          border: 1px solid #cbd5e1;
          color: #334155;
          padding: 4px 8px;
          border-radius: 4px;
          font-size: 11px;
          font-weight: 500;
          cursor: pointer;
          box-shadow: 0 1px 2px rgba(0,0,0,0.05);
          transition: background 0.15s;
        }}
        .tool-btn:hover {{ background: #f1f5f9; color: #0f172a; }}
        .help-badge {{
          position: absolute;
          bottom: 10px;
          right: 12px;
          background: rgba(255, 255, 255, 0.88);
          border: 1px solid #e2e8f0;
          color: #64748b;
          padding: 3px 8px;
          border-radius: 4px;
          font-size: 10px;
          pointer-events: none;
        }}
      </style>
      <script src="https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"></script>
      <script src="https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/controls/OrbitControls.js"></script>
    </head>
    <body>
      <div class="header-bar">
        <div class="title-badge">{title}</div>
      </div>
      <div class="toolbar">
        <button class="tool-btn" onclick="setView('iso')">Isometric</button>
        <button class="tool-btn" onclick="setView('front')">Front</button>
        <button class="tool-btn" onclick="setView('top')">Top</button>
        <button class="tool-btn" onclick="toggleEdges()">Edges</button>
      </div>
      <div id="viewport"></div>
      <div class="help-badge">🖱️ Drag: Orbit | Scroll: Zoom | Right-Click: Pan</div>

      <script>
        const stlBase64 = "{stl_b64}";
        
        function parseSTL(buffer) {{
            const reader = new DataView(buffer);
            const numFaces = reader.getUint32(80, true);
            const positions = new Float32Array(numFaces * 9);
            let offset = 84;
            for (let i = 0; i < numFaces; i++) {{
                offset += 12; // skip normal
                for (let j = 0; j < 9; j++) {{
                    positions[i * 9 + j] = reader.getFloat32(offset, true);
                    offset += 4;
                }}
                offset += 2; // skip attr count
            }}
            const geometry = new THREE.BufferGeometry();
            geometry.setAttribute('position', new THREE.BufferAttribute(positions, 3));
            geometry.computeVertexNormals();
            return geometry;
        }}

        const container = document.getElementById('viewport');
        const width = container.clientWidth || window.innerWidth;
        const height = container.clientHeight || window.innerHeight;

        const scene = new THREE.Scene();
        scene.background = new THREE.Color(0xf8fafc);

        const camera = new THREE.PerspectiveCamera(40, width / height, 0.1, 1000);
        const renderer = new THREE.WebGLRenderer({{ antialias: true, alpha: true }});
        renderer.setSize(width, height);
        renderer.setPixelRatio(window.devicePixelRatio || 1);
        renderer.shadowMap.enabled = true;
        container.appendChild(renderer.domElement);

        const controls = new THREE.OrbitControls(camera, renderer.domElement);
        controls.enableDamping = true;
        controls.dampingFactor = 0.05;

        // Lighting matching FreeCAD CAD viewport
        const ambientLight = new THREE.AmbientLight(0xffffff, 0.65);
        scene.add(ambientLight);

        const dirLight1 = new THREE.DirectionalLight(0xffffff, 0.75);
        dirLight1.position.set(60, 100, 80);
        scene.add(dirLight1);

        const dirLight2 = new THREE.DirectionalLight(0xdbeafe, 0.45);
        dirLight2.position.set(-80, -40, -60);
        scene.add(dirLight2);

        // Decode base64 STL
        const byteCharacters = atob(stlBase64);
        const byteNumbers = new Array(byteCharacters.length);
        for (let i = 0; i < byteCharacters.length; i++) {{
            byteNumbers[i] = byteCharacters.charCodeAt(i);
        }}
        const byteArray = new Uint8Array(byteNumbers);
        const geometry = parseSTL(byteArray.buffer);

        // Center geometry
        geometry.computeBoundingBox();
        const bbox = geometry.boundingBox;
        const center = new THREE.Vector3();
        bbox.getCenter(center);
        geometry.center();

        const maxDim = Math.max(bbox.max.x - bbox.min.x, bbox.max.y - bbox.min.y, bbox.max.z - bbox.min.z);
        
        // FreeCAD Metallic Material
        const material = new THREE.MeshStandardMaterial({{
            color: 0xc4ccd4,
            roughness: 0.35,
            metalness: 0.18,
            polygonOffset: true,
            polygonOffsetFactor: 1,
            polygonOffsetUnits: 1
        }});

        const mesh = new THREE.Mesh(geometry, material);
        scene.add(mesh);

        // Feature boundary edges (FreeCAD CAD black lines)
        const edgesGeom = new THREE.EdgesGeometry(geometry, 28);
        const edgesMat = new THREE.LineBasicMaterial({{ color: 0x1e293b, linewidth: 1.5 }});
        const wireframe = new THREE.LineSegments(edgesGeom, edgesMat);
        scene.add(wireframe);

        let initialDist = maxDim * 2.2;
        function setView(viewType) {{
            controls.reset();
            if (viewType === 'iso') {{
                camera.position.set(initialDist * 0.7, initialDist * 0.6, initialDist * 0.85);
            }} else if (viewType === 'front') {{
                camera.position.set(0, 0, initialDist * 1.3);
            }} else if (viewType === 'top') {{
                camera.position.set(0, initialDist * 1.3, 0);
            }}
            camera.lookAt(0, 0, 0);
            controls.target.set(0, 0, 0);
            controls.update();
        }}

        setView('iso');

        let showEdges = true;
        function toggleEdges() {{
            showEdges = !showEdges;
            wireframe.visible = showEdges;
        }}

        window.addEventListener('resize', () => {{
            const w = container.clientWidth;
            const h = container.clientHeight;
            camera.aspect = w / h;
            camera.updateProjectionMatrix();
            renderer.setSize(w, h);
        }});

        function animate() {{
            requestAnimationFrame(animate);
            controls.update();
            renderer.render(scene, camera);
        }}
        animate();
      </script>
    </body>
    </html>
    """
    return html

def render_cad_preview_component(preview_png_path: str, title: str = "CAD Model", height: int = 400):
    """
    Renders an interactive 3D WebGL viewer if the corresponding STL exists,
    otherwise falls back cleanly to the FreeCAD-styled PNG image.
    """
    stl_path = os.path.splitext(preview_png_path)[0] + ".stl" if preview_png_path else ""
    if stl_path and os.path.exists(stl_path):
        html_code = get_cad_viewer_html(stl_path, title=title, height=height)
        components.html(html_code, height=height + 10)
    elif preview_png_path and os.path.exists(preview_png_path):
        st.image(preview_png_path, caption=title, width='stretch')
