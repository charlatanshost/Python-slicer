"""
Advanced mesh handler with support for multiple file formats including 3MF, STEP, and AMF
Inspired by Orca Slicer's file handling capabilities
"""

import trimesh
import numpy as np
from pathlib import Path
import zipfile
import xml.etree.ElementTree as ET
from typing import List, Dict, Optional, Union, Tuple
import json
import tempfile
import shutil
import os

from mesh_handler import MeshHandler


class AdvancedMeshHandler:
    """Enhanced mesh handler with support for advanced file formats"""

    def __init__(self, file_path: str = None):
        self.file_path = file_path
        self.mesh = None  # Primary mesh for compatibility
        self.meshes = []  # Support for multiple meshes
        self.metadata = {}
        self.materials = {}
        self.print_settings = {}
        self.supports = []

        if file_path:
            self.load_file(file_path)

    def load_file(self, file_path: str) -> bool:
        """Load file with automatic format detection"""
        self.file_path = file_path
        file_ext = Path(file_path).suffix.lower()

        try:
            if file_ext == '.3mf':
                return self.load_3mf(file_path)
            elif file_ext == '.amf':
                return self.load_amf(file_path)
            elif file_ext in ['.step', '.stp']:
                return self.load_step(file_path)
            elif file_ext in ['.iges', '.igs']:
                return self.load_iges(file_path)
            elif file_ext == '.obj':
                return self.load_obj_advanced(file_path)
            elif file_ext in ['.stl', '.ply', '.off']:
                return self.load_standard_mesh(file_path)
            else:
                raise ValueError(f"Unsupported file format: {file_ext}")

        except Exception as e:
            print(f"Error loading file {file_path}: {e}")
            return False

    def _prepare_mesh(self):
        """Prepare mesh for slicing: position, repair, and validate"""
        if self.mesh is None:
            return

        # Position mesh with bottom at Z=0
        bounds = self.mesh.bounds
        z_offset = -bounds[0][2]  # Move bottom to Z=0
        self.mesh.apply_translation([0, 0, z_offset])

        # Center mesh on XY plane
        center_x = (bounds[0][0] + bounds[1][0]) / 2
        center_y = (bounds[0][1] + bounds[1][1]) / 2
        self.mesh.apply_translation([-center_x, -center_y, 0])

        # Fix mesh issues
        self.mesh.fix_normals()
        if not self.mesh.is_watertight:
            print("Warning: Mesh is not watertight. Attempting repair...")
            self.mesh.fill_holes()
            self.mesh.remove_degenerate_faces()
            self.mesh.remove_duplicate_faces()

            if not self.mesh.is_watertight:
                print("Warning: Could not make mesh watertight. Results may be unpredictable.")

    def load_3mf(self, file_path: str) -> bool:
        """Load 3MF (3D Manufacturing Format) files"""
        try:
            with zipfile.ZipFile(file_path, 'r') as zip_file:
                # Read 3D model
                if '3D/3dmodel.model' in zip_file.namelist():
                    model_data = zip_file.read('3D/3dmodel.model')
                    return self.parse_3mf_model(model_data, zip_file)
                else:
                    raise ValueError("Invalid 3MF file: missing 3dmodel.model")

        except Exception as e:
            print(f"Error loading 3MF file: {e}")
            return False

    def parse_3mf_model(self, model_data: bytes, zip_file: zipfile.ZipFile) -> bool:
        """Parse 3MF model XML data"""
        try:
            root = ET.fromstring(model_data)
            namespace = {'': 'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'}

            # Find mesh data
            meshes_found = 0
            for mesh_elem in root.findall('.//mesh', namespace):
                vertices = []
                triangles = []

                # Parse vertices
                vertices_elem = mesh_elem.find('vertices', namespace)
                if vertices_elem is not None:
                    for vertex in vertices_elem.findall('vertex', namespace):
                        x = float(vertex.get('x', 0))
                        y = float(vertex.get('y', 0))
                        z = float(vertex.get('z', 0))
                        vertices.append([x, y, z])

                # Parse triangles
                triangles_elem = mesh_elem.find('triangles', namespace)
                if triangles_elem is not None:
                    for triangle in triangles_elem.findall('triangle', namespace):
                        v1 = int(triangle.get('v1', 0))
                        v2 = int(triangle.get('v2', 0))
                        v3 = int(triangle.get('v3', 0))
                        triangles.append([v1, v2, v3])

                if vertices and triangles:
                    # Create trimesh object
                    mesh = trimesh.Trimesh(vertices=np.array(vertices),
                                         faces=np.array(triangles))
                    self.meshes.append(mesh)
                    meshes_found += 1

            # Parse metadata and settings
            self.parse_3mf_metadata(root, namespace)

            if meshes_found > 0:
                # Set primary mesh for compatibility
                self.mesh = self.meshes[0]
                self._prepare_mesh()
                return True
            else:
                raise ValueError("No valid meshes found in 3MF file")

        except Exception as e:
            print(f"Error parsing 3MF model: {e}")
            return False

    def parse_3mf_metadata(self, root: ET.Element, namespace: dict):
        """Parse 3MF metadata and print settings"""
        # Parse metadata
        metadata_elem = root.find('.//metadata', namespace)
        if metadata_elem is not None:
            for meta in metadata_elem.findall('meta', namespace):
                name = meta.get('name', '')
                value = meta.text or ''
                self.metadata[name] = value

        # Look for slicer settings (if embedded)
        for settings_elem in root.findall('.//settings', namespace):
            for setting in settings_elem.findall('setting', namespace):
                key = setting.get('key', '')
                value = setting.get('value', '')
                self.print_settings[key] = value

    def load_amf(self, file_path: str) -> bool:
        """Load AMF (Additive Manufacturing Format) files"""
        try:
            # AMF can be XML or compressed
            if file_path.endswith('.amf'):
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
            else:
                # Try as compressed
                with zipfile.ZipFile(file_path, 'r') as zip_file:
                    amf_files = [f for f in zip_file.namelist() if f.endswith('.amf')]
                    if amf_files:
                        content = zip_file.read(amf_files[0]).decode('utf-8')
                    else:
                        raise ValueError("No AMF file found in archive")

            return self.parse_amf_content(content)

        except Exception as e:
            print(f"Error loading AMF file: {e}")
            return False

    def parse_amf_content(self, content: str) -> bool:
        """Parse AMF XML content"""
        try:
            root = ET.fromstring(content)

            meshes_found = 0
            for object_elem in root.findall('.//object'):
                for mesh_elem in object_elem.findall('.//mesh'):
                    vertices = []
                    triangles = []

                    # Parse vertices
                    vertices_elem = mesh_elem.find('vertices')
                    if vertices_elem is not None:
                        for vertex in vertices_elem.findall('vertex'):
                            coords = vertex.find('coordinates')
                            if coords is not None:
                                x = float(coords.find('x').text or 0)
                                y = float(coords.find('y').text or 0)
                                z = float(coords.find('z').text or 0)
                                vertices.append([x, y, z])

                    # Parse triangles
                    volume_elem = mesh_elem.find('volume')
                    if volume_elem is not None:
                        for triangle in volume_elem.findall('triangle'):
                            v1 = int(triangle.find('v1').text or 0)
                            v2 = int(triangle.find('v2').text or 0)
                            v3 = int(triangle.find('v3').text or 0)
                            triangles.append([v1, v2, v3])

                    if vertices and triangles:
                        mesh = trimesh.Trimesh(vertices=np.array(vertices),
                                             faces=np.array(triangles))
                        self.meshes.append(mesh)
                        meshes_found += 1

            if meshes_found > 0:
                self.mesh = self.meshes[0]
                self._prepare_mesh()
                return True
            else:
                raise ValueError("No valid meshes found in AMF file")

        except Exception as e:
            print(f"Error parsing AMF content: {e}")
            return False

    def load_step(self, file_path: str) -> bool:
        """Load STEP files using OpenCASCADE (if available)"""
        try:
            # Try to use FreeCAD for STEP import
            return self.load_cad_with_freecad(file_path)
        except:
            # Fallback: try to use python-opencascade
            try:
                return self.load_step_with_occ(file_path)
            except:
                print("STEP file support requires FreeCAD or python-opencascade")
                return False

    def load_iges(self, file_path: str) -> bool:
        """Load IGES files"""
        try:
            return self.load_cad_with_freecad(file_path)
        except:
            print("IGES file support requires FreeCAD")
            return False

    def load_cad_with_freecad(self, file_path: str) -> bool:
        """Load CAD files using FreeCAD"""
        try:
            import FreeCAD
            import Part
            import Mesh

            # Create new document
            doc = FreeCAD.newDocument()

            # Import file
            if file_path.lower().endswith(('.step', '.stp')):
                Part.insert(file_path, doc.Name)
            elif file_path.lower().endswith(('.iges', '.igs')):
                Part.insert(file_path, doc.Name)
            else:
                raise ValueError(f"Unsupported CAD format")

            # Get imported objects
            objects = doc.Objects
            if not objects:
                raise ValueError("No objects imported from CAD file")

            # Convert to mesh
            meshes_created = 0
            for obj in objects:
                if hasattr(obj, 'Shape'):
                    # Create mesh from shape
                    mesh_obj = Mesh.Mesh()
                    mesh_obj.addFacets(obj.Shape.tessellate(0.1))

                    # Convert to trimesh
                    vertices = []
                    faces = []

                    for point in mesh_obj.Points:
                        vertices.append([point.x, point.y, point.z])

                    for facet in mesh_obj.Facets:
                        faces.append([facet.PointIndices[0],
                                    facet.PointIndices[1],
                                    facet.PointIndices[2]])

                    if vertices and faces:
                        trimesh_obj = trimesh.Trimesh(vertices=np.array(vertices),
                                                    faces=np.array(faces))
                        self.meshes.append(trimesh_obj)
                        meshes_created += 1

            # Clean up
            FreeCAD.closeDocument(doc.Name)

            if meshes_created > 0:
                self.mesh = self.meshes[0]
                self._prepare_mesh()
                return True
            else:
                raise ValueError("Failed to create meshes from CAD file")

        except ImportError:
            raise ImportError("FreeCAD not available for CAD file import")
        except Exception as e:
            print(f"Error loading CAD file with FreeCAD: {e}")
            return False

    def load_step_with_occ(self, file_path: str) -> bool:
        """Load STEP files using python-opencascade"""
        try:
            from OCC.Core import STEPControl_Reader, TopExp_Explorer, TopAbs_FACE
            from OCC.Core import BRepMesh_IncrementalMesh, BRep_Tool

            # Create STEP reader
            step_reader = STEPControl_Reader()
            status = step_reader.ReadFile(file_path)

            if status != 1:  # IFSelect_RetDone
                raise ValueError("Failed to read STEP file")

            # Transfer shapes
            step_reader.TransferRoots()
            shape = step_reader.OneShape()

            # Mesh the shape
            mesh = BRepMesh_IncrementalMesh(shape, 0.1)
            mesh.Perform()

            # Extract triangulation data
            vertices = []
            faces = []

            explorer = TopExp_Explorer(shape, TopAbs_FACE)
            while explorer.More():
                face = explorer.Current()
                location = BRep_Tool.Triangulation(face)

                if location:
                    # Extract vertices and triangles
                    # This is a simplified extraction
                    pass

                explorer.Next()

            # Note: Full OCC mesh extraction is complex
            # This is a placeholder for the full implementation
            print("STEP file loaded with OpenCASCADE (placeholder)")
            return False

        except ImportError:
            raise ImportError("python-opencascade not available")
        except Exception as e:
            print(f"Error loading STEP with OpenCASCADE: {e}")
            return False

    def load_obj_advanced(self, file_path: str) -> bool:
        """Load OBJ files with material support"""
        try:
            # Load with trimesh (includes MTL support)
            scene = trimesh.load(file_path)

            if isinstance(scene, trimesh.Scene):
                # Multiple objects
                for name, mesh in scene.geometry.items():
                    if isinstance(mesh, trimesh.Trimesh):
                        self.meshes.append(mesh)

                        # Store material info if available
                        if hasattr(mesh.visual, 'material'):
                            self.materials[name] = {
                                'diffuse': getattr(mesh.visual.material, 'diffuse', [255, 255, 255, 255]),
                                'ambient': getattr(mesh.visual.material, 'ambient', [255, 255, 255, 255]),
                                'specular': getattr(mesh.visual.material, 'specular', [255, 255, 255, 255])
                            }
            else:
                # Single mesh
                self.meshes.append(scene)

            if self.meshes:
                self.mesh = self.meshes[0]
                self._prepare_mesh()
                return True
            else:
                raise ValueError("No meshes found in OBJ file")

        except Exception as e:
            print(f"Error loading OBJ file: {e}")
            return False

    def load_standard_mesh(self, file_path: str) -> bool:
        """Load standard mesh formats (STL, PLY, OFF)"""
        try:
            mesh = trimesh.load(file_path)

            if isinstance(mesh, trimesh.Scene):
                # Take first mesh from scene
                for geometry in mesh.geometry.values():
                    if isinstance(geometry, trimesh.Trimesh):
                        self.mesh = geometry
                        self.meshes = [geometry]
                        break
            else:
                self.mesh = mesh
                self.meshes = [mesh]

            if self.mesh:
                self._prepare_mesh()
                return True
            else:
                raise ValueError("No valid mesh found")

        except Exception as e:
            print(f"Error loading mesh file: {e}")
            return False

    def export_3mf(self, output_path: str, include_settings: bool = True) -> bool:
        """Export model(s) to 3MF format"""
        try:
            # Create 3MF structure
            model_xml = self.create_3mf_model_xml()

            with zipfile.ZipFile(output_path, 'w', zipfile.ZIP_DEFLATED) as zip_file:
                # Add content types
                content_types = '''<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
    <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
    <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>
</Types>'''
                zip_file.writestr('[Content_Types].xml', content_types)

                # Add relationships
                rels = '''<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
    <Relationship Target="/3D/3dmodel.model" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel" Id="rel0"/>
</Relationships>'''
                zip_file.writestr('_rels/.rels', rels)

                # Add 3D model
                zip_file.writestr('3D/3dmodel.model', model_xml)

                # Add print settings if requested
                if include_settings and self.print_settings:
                    settings_xml = self.create_3mf_settings_xml()
                    zip_file.writestr('Metadata/Slic3r_PE.config', settings_xml)

            return True

        except Exception as e:
            print(f"Error exporting 3MF: {e}")
            return False

    def create_3mf_model_xml(self) -> str:
        """Create 3MF model XML content"""
        xml_content = '''<?xml version="1.0" encoding="UTF-8"?>
<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">
    <resources>'''

        # Add meshes
        for i, mesh in enumerate(self.meshes):
            xml_content += f'\n        <object id="{i+1}" type="model">'
            xml_content += '\n            <mesh>'

            # Add vertices
            xml_content += '\n                <vertices>'
            for vertex in mesh.vertices:
                xml_content += f'\n                    <vertex x="{vertex[0]}" y="{vertex[1]}" z="{vertex[2]}"/>'
            xml_content += '\n                </vertices>'

            # Add triangles
            xml_content += '\n                <triangles>'
            for face in mesh.faces:
                xml_content += f'\n                    <triangle v1="{face[0]}" v2="{face[1]}" v3="{face[2]}"/>'
            xml_content += '\n                </triangles>'

            xml_content += '\n            </mesh>'
            xml_content += '\n        </object>'

        xml_content += '''
    </resources>
    <build>'''

        # Add build items
        for i in range(len(self.meshes)):
            xml_content += f'\n        <item objectid="{i+1}"/>'

        xml_content += '''
    </build>
</model>'''

        return xml_content

    def create_3mf_settings_xml(self) -> str:
        """Create 3MF settings XML"""
        settings_xml = '''<?xml version="1.0" encoding="UTF-8"?>
<settings>'''

        for key, value in self.print_settings.items():
            settings_xml += f'\n    <setting key="{key}" value="{value}"/>'

        settings_xml += '\n</settings>'
        return settings_xml

    def get_mesh_count(self) -> int:
        """Get number of loaded meshes"""
        return len(self.meshes)

    def get_mesh(self, index: int = 0) -> Optional[trimesh.Trimesh]:
        """Get mesh by index"""
        if 0 <= index < len(self.meshes):
            return self.meshes[index]
        return None

    def get_all_meshes(self) -> List[trimesh.Trimesh]:
        """Get all loaded meshes"""
        return self.meshes.copy()

    def get_metadata(self) -> Dict:
        """Get file metadata"""
        return self.metadata.copy()

    def get_print_settings(self) -> Dict:
        """Get embedded print settings"""
        return self.print_settings.copy()

    def get_materials(self) -> Dict:
        """Get material information"""
        return self.materials.copy()

    def combine_meshes(self) -> trimesh.Trimesh:
        """Combine all meshes into one"""
        if not self.meshes:
            return None

        if len(self.meshes) == 1:
            return self.meshes[0]

        # Combine meshes
        combined = trimesh.util.concatenate(self.meshes)
        return combined

    def get_supported_formats(self) -> List[str]:
        """Get list of supported file formats"""
        return [
            '.stl', '.STL',
            '.obj', '.OBJ',
            '.ply', '.PLY',
            '.off', '.OFF',
            '.3mf', '.3MF',
            '.amf', '.AMF',
            '.step', '.STEP', '.stp', '.STP',
            '.iges', '.IGES', '.igs', '.IGS'
        ]

    def get_file_info(self) -> Dict:
        """Get comprehensive file information"""
        if not self.mesh:
            return {}

        info = {
            'file_path': self.file_path,
            'file_format': Path(self.file_path).suffix.upper() if self.file_path else 'Unknown',
            'mesh_count': len(self.meshes),
            'has_materials': bool(self.materials),
            'has_metadata': bool(self.metadata),
            'has_print_settings': bool(self.print_settings),
            'total_vertices': sum(len(mesh.vertices) for mesh in self.meshes),
            'total_faces': sum(len(mesh.faces) for mesh in self.meshes),
            'combined_volume': sum(mesh.volume for mesh in self.meshes if mesh.is_watertight),
            'combined_surface_area': sum(mesh.area for mesh in self.meshes)
        }

        # Add individual mesh info
        info['meshes'] = []
        for i, mesh in enumerate(self.meshes):
            mesh_info = {
                'index': i,
                'vertices': len(mesh.vertices),
                'faces': len(mesh.faces),
                'volume': mesh.volume if mesh.is_watertight else 0,
                'surface_area': mesh.area,
                'is_watertight': mesh.is_watertight,
                'is_valid': mesh.is_winding_consistent,
                'bounds': mesh.bounds.tolist()
            }
            info['meshes'].append(mesh_info)

        return info

    # Compatibility methods for the GUI
    def get_bounds(self) -> Tuple[np.ndarray, np.ndarray]:
        """Get mesh bounding box"""
        if self.mesh is None:
            return np.array([0, 0, 0]), np.array([0, 0, 0])
        return self.mesh.bounds[0], self.mesh.bounds[1]

    def get_size(self) -> np.ndarray:
        """Get mesh dimensions"""
        if self.mesh is None:
            return np.array([0, 0, 0])
        bounds = self.mesh.bounds
        return bounds[1] - bounds[0]

    def get_center(self) -> np.ndarray:
        """Get mesh center point"""
        if self.mesh is None:
            return np.array([0, 0, 0])
        bounds = self.mesh.bounds
        return (bounds[0] + bounds[1]) / 2

    def get_surface_area(self) -> float:
        """Get total surface area"""
        if self.mesh is None:
            return 0.0
        return self.mesh.area

    def get_volume(self) -> float:
        """Get mesh volume"""
        if self.mesh is None:
            return 0.0
        return self.mesh.volume if self.mesh.is_watertight else 0.0