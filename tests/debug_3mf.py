#!/usr/bin/env python3
"""
Debug 3MF loading issues with detailed error reporting
"""

import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
import sys
import traceback
import trimesh
import numpy as np
from advanced_mesh_handler import AdvancedMeshHandler


def debug_3mf_structure(file_path):
    """Debug the internal structure of a 3MF file"""
    print(f"Debugging 3MF file: {file_path}")
    print("=" * 60)

    if not Path(file_path).exists():
        print(f"[ERROR] File does not exist: {file_path}")
        return False

    try:
        with zipfile.ZipFile(file_path, 'r') as zip_file:
            print("FILES: ZIP Archive Contents:")
            for name in zip_file.namelist():
                info = zip_file.getinfo(name)
                print(f"   {name} ({info.file_size:,} bytes)")

            # Check for required files
            required_files = ['[Content_Types].xml', '_rels/.rels', '3D/3dmodel.model']
            print(f"\nCHECK: Required Files Check:")
            for req_file in required_files:
                exists = req_file in zip_file.namelist()
                status = "[OK]" if exists else "[MISSING]"
                print(f"   {status} {req_file}")

            # Read and parse 3D model
            if '3D/3dmodel.model' in zip_file.namelist():
                print(f"\nXML: Parsing 3D Model XML:")
                model_data = zip_file.read('3D/3dmodel.model')
                print(f"   XML size: {len(model_data):,} bytes")

                try:
                    root = ET.fromstring(model_data)
                    print(f"   Root element: {root.tag}")
                    print(f"   Namespace: {root.attrib}")

                    # Count elements
                    namespace = {'': 'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'}
                    objects = root.findall('.//object', namespace)
                    meshes = root.findall('.//mesh', namespace)
                    vertices_elements = root.findall('.//vertices', namespace)
                    triangles_elements = root.findall('.//triangles', namespace)

                    print(f"   Objects: {len(objects)}")
                    print(f"   Meshes: {len(meshes)}")
                    print(f"   Vertices elements: {len(vertices_elements)}")
                    print(f"   Triangles elements: {len(triangles_elements)}")

                    # Count actual vertices and triangles
                    total_vertices = 0
                    total_triangles = 0

                    for vertices_elem in vertices_elements:
                        vertex_count = len(vertices_elem.findall('vertex', namespace))
                        total_vertices += vertex_count
                        print(f"   Vertices in element: {vertex_count}")

                    for triangles_elem in triangles_elements:
                        triangle_count = len(triangles_elem.findall('triangle', namespace))
                        total_triangles += triangle_count
                        print(f"   Triangles in element: {triangle_count}")

                    print(f"   Total vertices: {total_vertices}")
                    print(f"   Total triangles: {total_triangles}")

                    return True

                except ET.ParseError as e:
                    print(f"   [ERROR] XML Parse Error: {e}")
                    return False
            else:
                print("   [ERROR] No 3D model file found")
                return False

    except zipfile.BadZipFile:
        print("[ERROR] Invalid ZIP file")
        return False
    except Exception as e:
        print(f"[ERROR] Error: {e}")
        traceback.print_exc()
        return False


def test_step_by_step_loading(file_path):
    """Test loading step by step to identify where it fails"""
    print(f"\nTEST: Step-by-step Loading Test: {file_path}")
    print("=" * 60)

    try:
        print("Step 1: Creating AdvancedMeshHandler...")
        handler = AdvancedMeshHandler()
        print("[OK] Handler created")

        print("Step 2: Setting file path...")
        handler.file_path = file_path
        print("[OK] File path set")

        print("Step 3: Detecting file format...")
        file_ext = Path(file_path).suffix.lower()
        print(f"[OK] Detected format: {file_ext}")

        print("Step 4: Calling load_3mf method...")
        result = handler.load_3mf(file_path)
        print(f"[OK] load_3mf returned: {result}")

        print("Step 5: Checking mesh attribute...")
        print(f"   Has mesh attribute: {hasattr(handler, 'mesh')}")
        print(f"   Mesh is not None: {handler.mesh is not None}")

        if handler.mesh:
            print(f"   Mesh type: {type(handler.mesh)}")
            print(f"   Vertices: {len(handler.mesh.vertices)}")
            print(f"   Faces: {len(handler.mesh.faces)}")
            print("[OK] Mesh loaded successfully!")
            return True
        else:
            print("[ERROR] Mesh is None")
            return False

    except Exception as e:
        print(f"[ERROR] Error in step-by-step loading: {e}")
        traceback.print_exc()
        return False


def test_direct_trimesh_loading(file_path):
    """Test if trimesh can load the 3MF file directly"""
    print(f"\nTEST: Direct Trimesh Loading Test: {file_path}")
    print("=" * 60)

    try:
        print("Attempting direct trimesh.load()...")
        mesh = trimesh.load(file_path)
        print(f"[OK] Trimesh loaded: {type(mesh)}")

        if isinstance(mesh, trimesh.Scene):
            print(f"   Scene with {len(mesh.geometry)} geometries")
            for name, geom in mesh.geometry.items():
                print(f"   - {name}: {type(geom)}")
                if isinstance(geom, trimesh.Trimesh):
                    print(f"     Vertices: {len(geom.vertices)}")
                    print(f"     Faces: {len(geom.faces)}")
        elif isinstance(mesh, trimesh.Trimesh):
            print(f"   Single mesh:")
            print(f"   Vertices: {len(mesh.vertices)}")
            print(f"   Faces: {len(mesh.faces)}")

        return True

    except Exception as e:
        print(f"[ERROR] Trimesh loading failed: {e}")
        traceback.print_exc()
        return False


def create_minimal_3mf():
    """Create a minimal 3MF file for testing"""
    print("\nTEST: Creating Minimal 3MF Test File...")
    print("=" * 60)

    # Minimal 3MF content
    content_types = '''<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
    <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
    <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>
</Types>'''

    rels = '''<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
    <Relationship Target="/3D/3dmodel.model" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel" Id="rel0"/>
</Relationships>'''

    # Simple triangle
    model = '''<?xml version="1.0" encoding="UTF-8"?>
<model unit="millimeter" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">
    <resources>
        <object id="1" type="model">
            <mesh>
                <vertices>
                    <vertex x="0" y="0" z="0"/>
                    <vertex x="10" y="0" z="0"/>
                    <vertex x="5" y="10" z="0"/>
                    <vertex x="5" y="5" z="5"/>
                </vertices>
                <triangles>
                    <triangle v1="0" v2="1" v3="2"/>
                    <triangle v1="0" v2="1" v3="3"/>
                    <triangle v1="1" v2="2" v3="3"/>
                    <triangle v1="2" v2="0" v3="3"/>
                </triangles>
            </mesh>
        </object>
    </resources>
    <build>
        <item objectid="1"/>
    </build>
</model>'''

    try:
        with zipfile.ZipFile('debug_minimal.3mf', 'w', zipfile.ZIP_DEFLATED) as zip_file:
            zip_file.writestr('[Content_Types].xml', content_types)
            zip_file.writestr('_rels/.rels', rels)
            zip_file.writestr('3D/3dmodel.model', model)

        print("[OK] Created debug_minimal.3mf")
        return True

    except Exception as e:
        print(f"[ERROR] Failed to create minimal 3MF: {e}")
        return False


def main():
    """Main debugging function"""
    test_files = []

    # Add command line file if provided
    if len(sys.argv) > 1:
        test_files.append(sys.argv[1])

    # Add our test files
    test_files.extend([
        'test_cube.3mf',
        'test_cylinder_with_settings.3mf'
    ])

    # Create minimal test file
    create_minimal_3mf()
    test_files.append('debug_minimal.3mf')

    # Test each file
    for file_path in test_files:
        if Path(file_path).exists():
            print("\n" + "=" * 80)
            debug_3mf_structure(file_path)
            test_direct_trimesh_loading(file_path)
            test_step_by_step_loading(file_path)
        else:
            print(f"\nWARNING: File not found: {file_path}")

    print("\n" + "=" * 80)
    print("Debugging complete!")


if __name__ == "__main__":
    main()