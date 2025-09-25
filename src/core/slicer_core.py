"""
Core slicing algorithms for 3-axis, 3+2, and 5-axis modes
"""

import trimesh
import numpy as np
from shapely.geometry import Polygon, LineString, MultiPolygon
from shapely.ops import unary_union
from sklearn.cluster import KMeans
from typing import List, Tuple, Optional, Dict, Any
import math

# Handle imports for both relative and direct usage
try:
    from ..config.config import SlicerConfig
    from .toolpath_gen import ToolpathGenerator
    from ..engines.nonplanar_slicer import NonPlanarSlicer
except ImportError:
    # Fallback for direct usage
    import sys
    from pathlib import Path
    sys.path.append(str(Path(__file__).parent.parent))
    from config.config import SlicerConfig
    from core.toolpath_gen import ToolpathGenerator
    from engines.nonplanar_slicer import NonPlanarSlicer


class SlicerCore:
    def __init__(self, config: SlicerConfig):
        self.config = config
        self.toolpath_gen = ToolpathGenerator(config)
        self.nonplanar_slicer = NonPlanarSlicer(config)

    def slice_mesh(self, mesh: trimesh.Trimesh) -> List[Dict[str, Any]]:
        """
        Main slicing function that routes to appropriate slicing mode

        Args:
            mesh: The 3D mesh to slice

        Returns:
            List of toolpath dictionaries containing layer information
        """
        # Check if non-planar mode is enabled
        if self.config.nonplanar_mode == '3axis_nonplanar':
            return self.nonplanar_slicer.slice_nonplanar(mesh, mode='3axis')
        elif self.config.nonplanar_mode == '5axis_nonplanar':
            return self.nonplanar_slicer.slice_nonplanar(mesh, mode='5axis')

        # Standard planar slicing
        if self.config.slicing_mode == '3axis':
            return self._slice_3axis(mesh)
        elif self.config.slicing_mode == '3plus2':
            return self._slice_3plus2(mesh)
        elif self.config.slicing_mode == '5axis':
            return self._slice_5axis(mesh)
        else:
            raise ValueError(f"Unknown slicing mode: {self.config.slicing_mode}")

    def _slice_3axis(self, mesh: trimesh.Trimesh) -> List[Dict[str, Any]]:
        """
        Basic 3-axis horizontal slicing

        Args:
            mesh: The 3D mesh to slice

        Returns:
            List of layer toolpaths
        """
        print("Performing 3-axis slicing...")

        # Generate layer heights
        bounds = mesh.bounds
        z_min, z_max = bounds[0][2], bounds[1][2]
        # First layer should be at z_min + layer_height/2 to center it properly
        layer_heights = np.arange(z_min + self.config.layer_height/2, z_max, self.config.layer_height)

        layers = []
        for i, z_height in enumerate(layer_heights):
            print(f"Processing layer {i+1}/{len(layer_heights)} at Z={z_height:.3f}")

            # Get cross-section at this height
            section = mesh.section(plane_origin=[0, 0, z_height],
                                 plane_normal=[0, 0, 1])

            if section is None:
                continue

            # Convert to 2D polygons
            polygons = self._section_to_polygons(section)

            if not polygons:
                continue

            # Generate toolpaths for this layer
            layer_data = {
                'layer_index': i,
                'z_height': z_height,
                'polygons': polygons,
                'toolpaths': self.toolpath_gen.generate_layer_toolpaths(polygons, z_height),
                'is_first_layer': i == 0
            }

            layers.append(layer_data)

        return layers

    def _slice_3plus2(self, mesh: trimesh.Trimesh) -> List[Dict[str, Any]]:
        """
        3+2 indexed slicing with fixed rotary axis positions

        Args:
            mesh: The 3D mesh to slice

        Returns:
            List of toolpath chunks for each index position
        """
        print("Performing 3+2 indexed slicing...")

        chunks = []
        for i, (angle_a, angle_b) in enumerate(self.config.index_angles):
            print(f"Processing index {i+1}/{len(self.config.index_angles)} - A:{angle_a}° B:{angle_b}°")

            # Create rotated copy of mesh
            rotated_mesh = mesh.copy()
            self._apply_rotations(rotated_mesh, angle_a, angle_b)

            # Slice rotated mesh as 3-axis
            rotated_layers = self._slice_3axis(rotated_mesh)

            # Transform toolpaths back to global coordinates
            global_layers = self._transform_layers_to_global(rotated_layers, angle_a, angle_b)

            chunk_data = {
                'index': i,
                'angle_a': angle_a,
                'angle_b': angle_b,
                'layers': global_layers
            }

            chunks.append(chunk_data)

        return chunks

    def _slice_5axis(self, mesh: trimesh.Trimesh) -> List[Dict[str, Any]]:
        """
        Continuous 5-axis slicing with multidirectional chunking

        Args:
            mesh: The 3D mesh to slice

        Returns:
            List of directional chunks with continuous 5-axis paths
        """
        print("Performing 5-axis continuous slicing...")

        # Chunk model based on surface normals
        chunks = self._chunk_model_by_normals(mesh, self.config.num_directions)

        chunk_data = []
        for i, chunk_mesh in enumerate(chunks):
            print(f"Processing chunk {i+1}/{len(chunks)}")

            # Determine primary direction for this chunk
            primary_normal = self._get_chunk_primary_normal(chunk_mesh)

            # Generate directional slicing for this chunk
            chunk_layers = self._slice_directional(chunk_mesh, primary_normal)

            chunk_info = {
                'chunk_index': i,
                'primary_normal': primary_normal.tolist(),
                'layers': chunk_layers,
                'mesh_bounds': chunk_mesh.bounds.tolist()
            }

            chunk_data.append(chunk_info)

        return chunk_data

    def _section_to_polygons(self, section) -> List[Polygon]:
        """
        Convert trimesh section to shapely polygons

        Args:
            section: Trimesh section object

        Returns:
            List of shapely Polygon objects
        """
        if section is None:
            return []

        polygons = []

        try:
            # Get 2D path from section
            if hasattr(section, 'discrete'):
                # Multiple disconnected paths
                for path in section.discrete:
                    if len(path) >= 3:  # Need at least 3 points for polygon
                        # Ensure path is closed
                        if not np.allclose(path[0], path[-1]):
                            path = np.vstack([path, path[0]])

                        polygon = Polygon(path[:, :2])  # Use only X,Y coordinates
                        if polygon.is_valid and polygon.area > 1e-6:  # Filter tiny polygons
                            polygons.append(polygon)

            elif hasattr(section, 'vertices'):
                # Single path
                path = section.vertices
                if len(path) >= 3:
                    if not np.allclose(path[0], path[-1]):
                        path = np.vstack([path, path[0]])

                    polygon = Polygon(path[:, :2])
                    if polygon.is_valid and polygon.area > 1e-6:
                        polygons.append(polygon)

        except Exception as e:
            print(f"Warning: Error converting section to polygons: {e}")

        return polygons

    def _chunk_model_by_normals(self, mesh: trimesh.Trimesh, num_chunks: int) -> List[trimesh.Trimesh]:
        """
        Divide mesh into chunks based on face normal clustering

        Args:
            mesh: Input mesh
            num_chunks: Number of chunks to create

        Returns:
            List of mesh chunks
        """
        if len(mesh.faces) == 0:
            return [mesh]

        # Cluster face normals
        normals = mesh.face_normals
        kmeans = KMeans(n_clusters=min(num_chunks, len(normals)), random_state=42)
        labels = kmeans.fit_predict(normals)

        chunks = []
        for i in range(num_chunks):
            # Get faces belonging to this cluster
            cluster_faces = np.where(labels == i)[0]

            if len(cluster_faces) > 0:
                try:
                    # Create submesh for this cluster
                    chunk_mesh = mesh.submesh([cluster_faces])[0]
                    if isinstance(chunk_mesh, trimesh.Trimesh) and len(chunk_mesh.faces) > 0:
                        chunks.append(chunk_mesh)
                except Exception as e:
                    print(f"Warning: Could not create chunk {i}: {e}")

        # If chunking failed, return original mesh
        if not chunks:
            chunks = [mesh]

        return chunks

    def _get_chunk_primary_normal(self, chunk_mesh: trimesh.Trimesh) -> np.ndarray:
        """Get the primary normal direction for a mesh chunk"""
        if len(chunk_mesh.faces) == 0:
            return np.array([0, 0, 1])

        # Average of face normals weighted by face area
        face_areas = chunk_mesh.area_faces
        weighted_normal = np.average(chunk_mesh.face_normals, weights=face_areas, axis=0)

        # Normalize
        norm = np.linalg.norm(weighted_normal)
        if norm > 0:
            return weighted_normal / norm
        else:
            return np.array([0, 0, 1])

    def _slice_directional(self, mesh: trimesh.Trimesh, direction: np.ndarray) -> List[Dict[str, Any]]:
        """
        Slice mesh in a specific direction for 5-axis printing

        Args:
            mesh: Mesh to slice
            direction: Normal direction for slicing planes

        Returns:
            List of layer data with 5-axis toolpaths
        """
        # For now, implement simplified directional slicing
        # Future: add full 5-axis kinematics and collision detection

        # Project mesh bounds along direction
        vertices = mesh.vertices
        projections = np.dot(vertices, direction)
        min_proj, max_proj = projections.min(), projections.max()

        # Create slicing planes perpendicular to direction
        num_layers = max(1, int((max_proj - min_proj) / self.config.layer_height))
        layer_positions = np.linspace(min_proj + self.config.layer_height, max_proj, num_layers)

        layers = []
        for i, position in enumerate(layer_positions):
            # Create plane at this position
            plane_origin = position * direction
            plane_normal = direction

            # Get cross-section
            section = mesh.section(plane_origin=plane_origin, plane_normal=plane_normal)

            if section is None:
                continue

            # Convert to polygons (in plane coordinates)
            polygons = self._section_to_polygons(section)

            if not polygons:
                continue

            # Generate 5-axis toolpaths (simplified for now)
            # Future: implement full inverse kinematics
            layer_data = {
                'layer_index': i,
                'position': position,
                'direction': direction.tolist(),
                'plane_origin': plane_origin.tolist(),
                'polygons': polygons,
                'toolpaths': self.toolpath_gen.generate_directional_toolpaths(polygons, direction, plane_origin)
            }

            layers.append(layer_data)

        return layers

    def _apply_rotations(self, mesh: trimesh.Trimesh, angle_a: float, angle_b: float):
        """Apply A and B axis rotations to mesh"""
        if angle_a != 0:
            rotation_a = trimesh.transformations.rotation_matrix(
                np.radians(angle_a), [0, 1, 0]  # A axis (Y rotation)
            )
            mesh.apply_transform(rotation_a)

        if angle_b != 0:
            rotation_b = trimesh.transformations.rotation_matrix(
                np.radians(angle_b), [1, 0, 0]  # B axis (X rotation)
            )
            mesh.apply_transform(rotation_b)

    def _transform_layers_to_global(self, layers: List[Dict[str, Any]],
                                  angle_a: float, angle_b: float) -> List[Dict[str, Any]]:
        """Transform toolpaths from rotated coordinate system back to global"""
        # Create inverse transformation matrix
        transform = np.eye(4)

        if angle_b != 0:
            rotation_b = trimesh.transformations.rotation_matrix(
                -np.radians(angle_b), [1, 0, 0]
            )
            transform = np.dot(transform, rotation_b)

        if angle_a != 0:
            rotation_a = trimesh.transformations.rotation_matrix(
                -np.radians(angle_a), [0, 1, 0]
            )
            transform = np.dot(transform, rotation_a)

        # Apply transformation to toolpaths
        for layer in layers:
            # Add rotation information for G-code generation
            layer['angle_a'] = angle_a
            layer['angle_b'] = angle_b
            layer['global_transform'] = transform

        return layers


def slice_model_cli(input_file: str, mode: str, layer_height: float, output_file: str = None):
    """
    Command line interface for slicing models.

    Args:
        input_file: Path to STL/OBJ file
        mode: Slicing mode ('3axis', '3plus2', '5axis')
        layer_height: Layer height in mm
        output_file: Output G-code file path
    """
    from pathlib import Path
    try:
        from ..core.mesh_handler import MeshHandler
        from ..core.gcode_writer import GCodeWriter
        from ..config.config import SlicerConfig
    except ImportError:
        # Fallback for direct CLI usage
        from core.mesh_handler import MeshHandler
        from core.gcode_writer import GCodeWriter
        from config.config import SlicerConfig

    # Validate input file
    input_path = Path(input_file)
    if not input_path.exists():
        print(f"Error: Input file '{input_file}' not found")
        return False

    if output_file is None:
        output_file = f"output_{mode}_{layer_height}mm.gcode"

    try:
        # Load configuration
        config = SlicerConfig()
        config.layer_height = layer_height
        config.slicing_mode = mode

        print(f"Loading model: {input_path}")
        mesh_handler = MeshHandler(str(input_path))

        print(f"Slicing in {mode} mode with {layer_height}mm layer height")
        slicer = SlicerCore(config)
        toolpaths = slicer.slice_mesh(mesh_handler.mesh)

        print(f"Generating G-code: {output_file}")
        gcode_writer = GCodeWriter(config)
        gcode_writer.write_gcode(toolpaths, output_file)

        print(f"Slicing complete! Output saved to: {output_file}")
        print(f"Generated {len(toolpaths)} layers")
        return True

    except Exception as e:
        print(f"Error during slicing: {e}")
        return False