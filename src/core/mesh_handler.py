"""
Mesh handling and preparation for 5-axis slicing
"""

import trimesh
import numpy as np
from typing import Tuple, Optional


class MeshHandler:
    def __init__(self, file_path: str):
        """
        Initialize mesh handler and load 3D model

        Args:
            file_path: Path to STL, OBJ, or other supported 3D model file
        """
        self.file_path = file_path
        self.mesh = self._load_mesh(file_path)
        self._prepare_mesh()

    def _load_mesh(self, file_path: str) -> trimesh.Trimesh:
        """Load mesh from file with error handling"""
        try:
            mesh = trimesh.load(file_path)

            # Handle case where multiple meshes are loaded
            if isinstance(mesh, trimesh.Scene):
                # Combine all geometries into single mesh
                mesh = trimesh.util.concatenate(
                    [geometry for geometry in mesh.geometry.values()
                     if isinstance(geometry, trimesh.Trimesh)]
                )

            if not isinstance(mesh, trimesh.Trimesh):
                raise ValueError(f"File {file_path} does not contain a valid mesh")

            return mesh

        except Exception as e:
            raise RuntimeError(f"Failed to load mesh from {file_path}: {e}")

    def _prepare_mesh(self):
        """Prepare mesh for slicing: position, repair, and validate"""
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

    def get_bounds(self) -> Tuple[np.ndarray, np.ndarray]:
        """Get mesh bounding box"""
        return self.mesh.bounds[0], self.mesh.bounds[1]

    def get_size(self) -> np.ndarray:
        """Get mesh dimensions"""
        bounds = self.mesh.bounds
        return bounds[1] - bounds[0]

    def get_center(self) -> np.ndarray:
        """Get mesh center point"""
        bounds = self.mesh.bounds
        return (bounds[0] + bounds[1]) / 2

    def get_surface_area(self) -> float:
        """Get total surface area"""
        return self.mesh.area

    def get_volume(self) -> float:
        """Get mesh volume"""
        return self.mesh.volume if self.mesh.is_watertight else 0.0

    def rotate_mesh(self, angle_x: float = 0, angle_y: float = 0, angle_z: float = 0):
        """
        Rotate mesh around X, Y, Z axes

        Args:
            angle_x, angle_y, angle_z: Rotation angles in degrees
        """
        if angle_x != 0:
            rotation = trimesh.transformations.rotation_matrix(
                np.radians(angle_x), [1, 0, 0]
            )
            self.mesh.apply_transform(rotation)

        if angle_y != 0:
            rotation = trimesh.transformations.rotation_matrix(
                np.radians(angle_y), [0, 1, 0]
            )
            self.mesh.apply_transform(rotation)

        if angle_z != 0:
            rotation = trimesh.transformations.rotation_matrix(
                np.radians(angle_z), [0, 0, 1]
            )
            self.mesh.apply_transform(rotation)

    def scale_mesh(self, scale_factor: float):
        """Scale mesh uniformly"""
        self.mesh.apply_scale(scale_factor)

    def get_layer_heights(self, layer_height: float, adaptive: bool = False) -> np.ndarray:
        """
        Generate layer heights for slicing

        Args:
            layer_height: Base layer height
            adaptive: Whether to use adaptive layer heights

        Returns:
            Array of Z heights for slicing
        """
        bounds = self.mesh.bounds
        z_min, z_max = bounds[0][2], bounds[1][2]

        if adaptive:
            # Future: implement adaptive layer heights based on surface curvature
            pass

        # For now, use uniform layer heights
        # First layer should be at z_min + layer_height/2 to center it properly
        return np.arange(z_min + layer_height/2, z_max, layer_height)

    def get_mesh_info(self) -> dict:
        """Get comprehensive mesh information"""
        bounds = self.mesh.bounds
        size = self.get_size()

        return {
            'file_path': self.file_path,
            'vertices': len(self.mesh.vertices),
            'faces': len(self.mesh.faces),
            'bounds_min': bounds[0].tolist(),
            'bounds_max': bounds[1].tolist(),
            'size': size.tolist(),
            'center': self.get_center().tolist(),
            'surface_area': self.get_surface_area(),
            'volume': self.get_volume(),
            'is_watertight': self.mesh.is_watertight,
            'is_valid': self.mesh.is_winding_consistent
        }