"""
Create a simple test 3MF file for testing the advanced mesh handler
"""

import zipfile
import xml.etree.ElementTree as ET
import trimesh
import numpy as np


def create_simple_3mf():
    """Create a simple 3MF file with a cube"""

    # Create a simple cube mesh
    cube = trimesh.creation.box(extents=[20, 20, 20])

    # Create 3MF model XML
    model_xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">
    <metadata>
        <meta name="Title">Test Cube</meta>
        <meta name="Designer">5-Axis Python Slicer</meta>
        <meta name="Description">Simple test cube for 3MF format testing</meta>
    </metadata>
    <resources>
        <object id="1" type="model">
            <mesh>
                <vertices>'''

    # Add vertices
    for vertex in cube.vertices:
        model_xml += f'\n                    <vertex x="{vertex[0]:.6f}" y="{vertex[1]:.6f}" z="{vertex[2]:.6f}"/>'

    model_xml += '\n                </vertices>\n                <triangles>'

    # Add triangles
    for face in cube.faces:
        model_xml += f'\n                    <triangle v1="{face[0]}" v2="{face[1]}" v3="{face[2]}"/>'

    model_xml += '''
                </triangles>
            </mesh>
        </object>
    </resources>
    <build>
        <item objectid="1"/>
    </build>
</model>'''

    # Create content types XML
    content_types = '''<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
    <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
    <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>
</Types>'''

    # Create relationships XML
    rels = '''<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
    <Relationship Target="/3D/3dmodel.model" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel" Id="rel0"/>
</Relationships>'''

    # Create 3MF file
    with zipfile.ZipFile('test_cube.3mf', 'w', zipfile.ZIP_DEFLATED) as zip_file:
        zip_file.writestr('[Content_Types].xml', content_types)
        zip_file.writestr('_rels/.rels', rels)
        zip_file.writestr('3D/3dmodel.model', model_xml)

    print("Created test_cube.3mf")


def create_3mf_with_settings():
    """Create a 3MF file with embedded print settings"""

    # Create a cylinder mesh
    cylinder = trimesh.creation.cylinder(radius=10, height=30)

    # Create model XML with print settings
    model_xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">
    <metadata>
        <meta name="Title">Test Cylinder with Settings</meta>
        <meta name="Designer">5-Axis Python Slicer</meta>
        <meta name="Description">Cylinder with embedded print settings</meta>
        <meta name="PrintTemperature">210</meta>
        <meta name="BedTemperature">70</meta>
        <meta name="LayerHeight">0.15</meta>
        <meta name="InfillDensity">25</meta>
    </metadata>
    <resources>
        <object id="1" type="model">
            <mesh>
                <vertices>'''

    # Add vertices
    for vertex in cylinder.vertices:
        model_xml += f'\n                    <vertex x="{vertex[0]:.6f}" y="{vertex[1]:.6f}" z="{vertex[2]:.6f}"/>'

    model_xml += '\n                </vertices>\n                <triangles>'

    # Add triangles
    for face in cylinder.faces:
        model_xml += f'\n                    <triangle v1="{face[0]}" v2="{face[1]}" v3="{face[2]}"/>'

    model_xml += '''
                </triangles>
            </mesh>
        </object>
    </resources>
    <build>
        <item objectid="1"/>
    </build>
    <settings>
        <setting key="layer_height" value="0.15"/>
        <setting key="print_temperature" value="210"/>
        <setting key="bed_temperature" value="70"/>
        <setting key="infill_density" value="0.25"/>
        <setting key="print_speed" value="60"/>
    </settings>
</model>'''

    # Content types and relationships (same as before)
    content_types = '''<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
    <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
    <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>
</Types>'''

    rels = '''<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
    <Relationship Target="/3D/3dmodel.model" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel" Id="rel0"/>
</Relationships>'''

    # Create 3MF file
    with zipfile.ZipFile('test_cylinder_with_settings.3mf', 'w', zipfile.ZIP_DEFLATED) as zip_file:
        zip_file.writestr('[Content_Types].xml', content_types)
        zip_file.writestr('_rels/.rels', rels)
        zip_file.writestr('3D/3dmodel.model', model_xml)

    print("Created test_cylinder_with_settings.3mf")


if __name__ == "__main__":
    create_simple_3mf()
    create_3mf_with_settings()
    print("\nTest 3MF files created:")
    print("- test_cube.3mf (simple cube)")
    print("- test_cylinder_with_settings.3mf (cylinder with embedded settings)")
    print("\nYou can now test loading these in the advanced GUI!")