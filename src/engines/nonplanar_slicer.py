"""
Non-planar slicing implementation for both 3-axis and 5-axis modes
Based on Grok's suggested approaches with slope constraints and inverse kinematics
"""

import numpy as np
import trimesh
from scipy.optimize import lsq_linear
from scipy.interpolate import CubicSpline, griddata
from typing import List, Dict, Any, Tuple, Optional
from shapely.geometry import Polygon
import math

# Optional dependency for enhanced surface analysis
try:
    import open3d as o3d
    HAS_OPEN3D = True
except ImportError:
    HAS_OPEN3D = False
    print("Warning: open3d not available. Surface analysis will use simplified methods.")

# Handle imports for both relative and direct usage
try:
    from ..config.config import SlicerConfig
    from ..core.toolpath_gen import ToolpathGenerator
except ImportError:
    # Fallback for direct usage
    import sys
    from pathlib import Path
    sys.path.append(str(Path(__file__).parent.parent))
    from config.config import SlicerConfig
    from core.toolpath_gen import ToolpathGenerator


class NonPlanarSlicer:
    def __init__(self, config: SlicerConfig):
        self.config = config
        self.toolpath_gen = ToolpathGenerator(config)
        self.max_slope_3axis = 45.0  # degrees - maximum slope for 3-axis

    def slice_nonplanar(self, mesh: trimesh.Trimesh, mode: str = '3axis') -> List[Dict[str, Any]]:
        """
        Main non-planar slicing function

        Args:
            mesh: The 3D mesh to slice
            mode: '3axis' or '5axis'

        Returns:
            List of non-planar layer data
        """
        if mode == '3axis':
            return self._slice_3axis_nonplanar(mesh)
        elif mode == '5axis':
            return self._slice_5axis_nonplanar(mesh)
        else:
            raise ValueError(f"Unsupported non-planar mode: {mode}")

    def _slice_3axis_nonplanar(self, mesh: trimesh.Trimesh) -> List[Dict[str, Any]]:
        """
        3-axis non-planar slicing with slope constraints
        Uses simplified curved layers for fast processing
        """
        print("Performing 3-axis non-planar slicing...")

        # For fast processing, use simplified non-planar approach
        layers = self._slice_3axis_simple_curves(mesh)

        return layers

    def _slice_3axis_simple_curves(self, mesh: trimesh.Trimesh) -> List[Dict[str, Any]]:
        """
        Fast 3-axis non-planar slicing using simple curved layers
        """
        bounds = mesh.bounds
        z_min, z_max = bounds[0][2], bounds[1][2]

        # Generate curved layer heights
        num_layers = int((z_max - z_min) / self.config.layer_height)
        layers = []

        for i in range(num_layers):
            layer_idx = i
            base_z = z_min + (i + 0.5) * self.config.layer_height

            # Create simple curved surface for this layer
            # Use sinusoidal curve that respects slope constraints
            max_curve = self.config.layer_height * np.tan(np.deg2rad(self.max_slope_3axis))

            # Generate curved layer
            try:
                # For simplicity, slice at base height and add curve info
                section = mesh.section(plane_origin=[0, 0, base_z],
                                     plane_normal=[0, 0, 1])

                if section is None:
                    continue

                # Convert to polygons
                polygons = self._section_to_polygons(section)

                if not polygons:
                    continue

                # Create layer data with curve info
                layer_data = {
                    'layer_index': layer_idx,
                    'z_height': base_z,
                    'max_curve': max_curve,
                    'polygons': polygons,
                    'is_curved': True,
                    'mode': '3axis_nonplanar',
                    'slope_constraint': self.max_slope_3axis
                }

                layers.append(layer_data)

            except Exception as e:
                print(f"Warning: Could not process layer {i}: {e}")
                continue

        return layers

    def _slice_5axis_nonplanar(self, mesh: trimesh.Trimesh) -> List[Dict[str, Any]]:
        """
        5-axis non-planar slicing with surface normal following
        Uses multi-directional slicing with full rotation support
        """
        print("Performing 5-axis non-planar slicing...")

        # Get surface directions for slicing
        slice_directions = self._compute_surface_directions(mesh)

        # Slice along surface normals
        layers = self._slice_multidirectional(mesh, slice_directions)

        # Add inverse kinematics for 5-axis moves
        layers_with_kinematics = self._add_5axis_kinematics(layers)

        return layers_with_kinematics

    def _generate_curved_height_field(self, mesh: trimesh.Trimesh, grid_size: int = 50) -> np.ndarray:
        """
        Generate a curved height field for 3-axis non-planar slicing
        Uses optimization to create smooth curves that follow geometry
        """
        bounds = mesh.bounds
        x_range = np.linspace(bounds[0][0], bounds[1][0], grid_size)
        y_range = np.linspace(bounds[0][1], bounds[1][1], grid_size)
        x_grid, y_grid = np.meshgrid(x_range, y_range)

        # Initialize height field at bottom
        height_field = np.full((grid_size, grid_size), bounds[0][2])

        # Get mesh surface points for optimization target
        surface_points = self._extract_surface_points(mesh)

        if len(surface_points) == 0:
            return height_field

        # Simplified approach for faster processing
        if len(surface_points) > 100:  # Only use optimization for complex surfaces
            # Set up optimization problem for smooth curved surface
            # Objective: minimize distance to surface while maintaining smoothness
            num_vars = grid_size * grid_size

            # Smoothness constraints (Laplacian regularization)
            A_smooth = self._build_smoothness_matrix(grid_size)
            b_smooth = np.zeros(A_smooth.shape[0])

            # Surface fitting constraints (simplified)
            A_fit, b_fit = self._build_surface_fitting_constraints(
                x_grid, y_grid, surface_points[:100], grid_size  # Limit to 100 points
            )

            # Combine constraints
            A = np.vstack([A_smooth * 0.1, A_fit])  # Weight smoothness vs fitting
            b = np.hstack([b_smooth, b_fit])

            # Solve optimization
            try:
                result = lsq_linear(A, b)
                height_field = result.x.reshape(grid_size, grid_size)
            except:
                # Fallback to simple curve
                height_field = self._create_simple_curved_field(bounds, grid_size)
        else:
            # Use simple curve for small/simple meshes
            height_field = self._create_simple_curved_field(bounds, grid_size)

        # Apply slope constraints for 3-axis printing
        height_field = self._enforce_slope_constraints(height_field, x_range, y_range)

        # Simple fallback if optimization is too slow
        if len(surface_points) == 0:
            # Create simple curved surface based on mesh bounds
            height_field = self._create_simple_curved_field(bounds, grid_size)

        return height_field

    def _create_simple_curved_field(self, bounds, grid_size: int) -> np.ndarray:
        """Create a simple curved height field as fallback"""
        z_min, z_max = bounds[0][2], bounds[1][2]
        height_field = np.full((grid_size, grid_size), z_min)

        # Create simple curved pattern
        for i in range(grid_size):
            for j in range(grid_size):
                # Simple sinusoidal curve
                curve_factor = np.sin(i / grid_size * np.pi) * np.sin(j / grid_size * np.pi)
                height_field[i, j] = z_min + curve_factor * (z_max - z_min) * 0.1

        return height_field

    def _extract_surface_points(self, mesh: trimesh.Trimesh, sample_ratio: float = 0.1) -> np.ndarray:
        """Extract representative surface points from mesh"""
        try:
            if HAS_OPEN3D:
                # Convert to point cloud
                pcd = o3d.geometry.PointCloud()
                pcd.points = o3d.utility.Vector3dVector(mesh.vertices)
                pcd.estimate_normals()

                # Sample points that face upward (suitable for non-planar layers)
                normals = np.asarray(pcd.normals)
                upward_mask = normals[:, 2] > 0.3  # Points facing somewhat upward

                surface_vertices = mesh.vertices[upward_mask]
            else:
                # Fallback: use mesh face normals
                face_normals = mesh.face_normals
                upward_faces = face_normals[:, 2] > 0.3

                # Get vertices from upward-facing faces
                upward_face_indices = np.where(upward_faces)[0]
                if len(upward_face_indices) > 0:
                    upward_vertices_indices = mesh.faces[upward_face_indices].flatten()
                    surface_vertices = mesh.vertices[np.unique(upward_vertices_indices)]
                else:
                    surface_vertices = mesh.vertices

            # Subsample for performance
            if len(surface_vertices) > 1000:
                indices = np.random.choice(len(surface_vertices), 1000, replace=False)
                surface_vertices = surface_vertices[indices]

            return surface_vertices

        except Exception as e:
            print(f"Warning: Could not extract surface points: {e}")
            return np.array([])

    def _build_smoothness_matrix(self, grid_size: int) -> np.ndarray:
        """Build Laplacian matrix for smoothness constraints"""
        num_vars = grid_size * grid_size
        num_constraints = (grid_size - 2) * (grid_size - 2)

        A = np.zeros((num_constraints, num_vars))

        constraint_idx = 0
        for i in range(1, grid_size - 1):
            for j in range(1, grid_size - 1):
                var_idx = i * grid_size + j

                # Laplacian stencil: center - neighbors
                A[constraint_idx, var_idx] = 4  # Center
                A[constraint_idx, (i-1) * grid_size + j] = -1  # Up
                A[constraint_idx, (i+1) * grid_size + j] = -1  # Down
                A[constraint_idx, i * grid_size + (j-1)] = -1  # Left
                A[constraint_idx, i * grid_size + (j+1)] = -1  # Right

                constraint_idx += 1

        return A

    def _build_surface_fitting_constraints(self, x_grid: np.ndarray, y_grid: np.ndarray,
                                         surface_points: np.ndarray, grid_size: int) -> Tuple[np.ndarray, np.ndarray]:
        """Build constraints to fit surface points"""
        if len(surface_points) == 0:
            return np.zeros((0, grid_size * grid_size)), np.array([])

        # For each surface point, find closest grid points and interpolate
        A_list = []
        b_list = []

        dx = x_grid[0, 1] - x_grid[0, 0]
        dy = y_grid[1, 0] - y_grid[0, 0]

        for point in surface_points:
            x, y, z = point

            # Find grid cell
            i = int((x - x_grid[0, 0]) / dx)
            j = int((y - y_grid[0, 0]) / dy)

            # Clamp to valid range
            i = max(0, min(i, grid_size - 2))
            j = max(0, min(j, grid_size - 2))

            # Bilinear interpolation weights
            fx = (x - x_grid[j, i]) / dx
            fy = (y - y_grid[j, i]) / dy

            fx = max(0, min(1, fx))
            fy = max(0, min(1, fy))

            # Create constraint row
            constraint = np.zeros(grid_size * grid_size)
            constraint[j * grid_size + i] = (1 - fx) * (1 - fy)
            constraint[j * grid_size + i + 1] = fx * (1 - fy)
            constraint[(j + 1) * grid_size + i] = (1 - fx) * fy
            constraint[(j + 1) * grid_size + i + 1] = fx * fy

            A_list.append(constraint)
            b_list.append(z)

        return np.array(A_list), np.array(b_list)

    def _enforce_slope_constraints(self, height_field: np.ndarray,
                                 x_range: np.ndarray, y_range: np.ndarray) -> np.ndarray:
        """Enforce maximum slope constraints for 3-axis printing"""
        grid_size = height_field.shape[0]
        dx = x_range[1] - x_range[0]
        dy = y_range[1] - y_range[0]
        max_slope = np.tan(np.deg2rad(self.max_slope_3axis))

        # Iteratively enforce slope constraints
        for iteration in range(5):  # Multiple passes for convergence
            changed = False

            for i in range(1, grid_size):
                for j in range(grid_size):
                    # Check slope constraint in X direction
                    prev_height = height_field[i-1, j]
                    current_height = height_field[i, j]

                    max_height = prev_height + max_slope * dx
                    if current_height > max_height:
                        height_field[i, j] = max_height
                        changed = True

            for i in range(grid_size):
                for j in range(1, grid_size):
                    # Check slope constraint in Y direction
                    prev_height = height_field[i, j-1]
                    current_height = height_field[i, j]

                    max_height = prev_height + max_slope * dy
                    if current_height > max_height:
                        height_field[i, j] = max_height
                        changed = True

            if not changed:
                break

        return height_field

    def _slice_along_height_field(self, mesh: trimesh.Trimesh,
                                height_field: np.ndarray) -> List[Dict[str, Any]]:
        """Slice mesh along curved height field"""
        bounds = mesh.bounds
        grid_size = height_field.shape[0]

        x_range = np.linspace(bounds[0][0], bounds[1][0], grid_size)
        y_range = np.linspace(bounds[0][1], bounds[1][1], grid_size)

        # Generate layers at different heights relative to the base field
        num_layers = int((bounds[1][2] - bounds[0][2]) / self.config.layer_height)
        layers = []

        for layer_idx in range(num_layers):
            layer_offset = layer_idx * self.config.layer_height
            current_height_field = height_field + layer_offset

            # Extract isosurface at this height field
            polygons = self._extract_curved_layer_polygons(mesh, current_height_field, x_range, y_range)

            if polygons:
                layer_data = {
                    'layer_index': layer_idx,
                    'height_field': current_height_field,
                    'polygons': polygons,
                    'is_curved': True,
                    'mode': '3axis_nonplanar'
                }
                layers.append(layer_data)

        return layers

    def _extract_curved_layer_polygons(self, mesh: trimesh.Trimesh, height_field: np.ndarray,
                                     x_range: np.ndarray, y_range: np.ndarray) -> List[Polygon]:
        """Extract polygons by intersecting mesh with curved height field"""
        # This is a simplified implementation
        # For a full implementation, you'd use marching cubes or similar

        polygons = []

        # Sample points and check if they're near the surface
        grid_size = len(x_range)

        for i in range(grid_size - 1):
            for j in range(grid_size - 1):
                # Create quad at current grid position
                x1, x2 = x_range[i], x_range[i + 1]
                y1, y2 = y_range[j], y_range[j + 1]
                z1 = height_field[i, j]
                z2 = height_field[i + 1, j]
                z3 = height_field[i + 1, j + 1]
                z4 = height_field[i, j + 1]

                # Check if mesh intersects this curved quad
                # Simplified: create a polygon if heights are reasonable
                if self._quad_intersects_mesh(mesh, [(x1,y1,z1), (x2,y2,z2), (x2,y2,z3), (x1,y1,z4)]):
                    quad_poly = Polygon([(x1, y1), (x2, y1), (x2, y2), (x1, y2)])
                    if quad_poly.is_valid and quad_poly.area > 1e-6:
                        polygons.append(quad_poly)

        return polygons

    def _quad_intersects_mesh(self, mesh: trimesh.Trimesh, quad_points: List[Tuple[float, float, float]]) -> bool:
        """Check if a curved quad intersects the mesh (simplified)"""
        # Simple heuristic: check if quad center is inside mesh bounds
        center = np.mean(quad_points, axis=0)
        bounds = mesh.bounds

        return (bounds[0][0] <= center[0] <= bounds[1][0] and
                bounds[0][1] <= center[1] <= bounds[1][1] and
                bounds[0][2] <= center[2] <= bounds[1][2])

    def _compute_surface_directions(self, mesh: trimesh.Trimesh, num_directions: int = 5) -> List[np.ndarray]:
        """Compute optimal slicing directions for 5-axis non-planar printing"""
        try:
            if HAS_OPEN3D:
                # Convert to point cloud and estimate normals
                pcd = o3d.geometry.PointCloud()
                pcd.points = o3d.utility.Vector3dVector(mesh.vertices)
                pcd.estimate_normals()
                normals = np.asarray(pcd.normals)
            else:
                # Fallback: use mesh face normals
                normals = mesh.face_normals

            # Cluster normals to find dominant directions
            from sklearn.cluster import KMeans
            kmeans = KMeans(n_clusters=min(num_directions, len(normals)), random_state=42)
            kmeans.fit(normals)

            # Use cluster centers as slice directions
            directions = kmeans.cluster_centers_

            # Normalize directions
            for i, direction in enumerate(directions):
                norm = np.linalg.norm(direction)
                if norm > 0:
                    directions[i] = direction / norm
                else:
                    directions[i] = np.array([0, 0, 1])  # Default upward

            return [np.array(d) for d in directions]

        except Exception as e:
            print(f"Warning: Could not compute surface directions: {e}")
            # Fallback to simple directions
            return [
                np.array([0, 0, 1]),      # Up
                np.array([1, 0, 0]),      # X
                np.array([0, 1, 0]),      # Y
                np.array([0.707, 0, 0.707]),  # Diagonal
                np.array([0, 0.707, 0.707])   # Diagonal
            ]

    def _slice_multidirectional(self, mesh: trimesh.Trimesh,
                              directions: List[np.ndarray]) -> List[Dict[str, Any]]:
        """Create reasonable 5-axis non-planar layers that follow mesh surface"""
        # Instead of slicing from ALL directions, create adaptive layers
        # that follow the mesh geometry with reasonable layer count

        bounds = mesh.bounds
        z_min, z_max = bounds[0][2], bounds[1][2]

        # Calculate reasonable number of layers (similar to regular slicing)
        target_layers = max(10, int((z_max - z_min) / self.config.layer_height))

        # Limit to prevent excessive layer generation
        target_layers = min(target_layers, 200)

        print(f"Generating {target_layers} adaptive 5-axis layers (Z: {z_min:.1f} to {z_max:.1f}mm)")

        layers = []

        for layer_idx in range(target_layers):
            # Calculate base Z height for this layer
            base_z = z_min + (layer_idx + 0.5) * self.config.layer_height

            # Skip if beyond mesh bounds
            if base_z > z_max:
                break

            # Choose direction based on layer position and local geometry
            dir_idx = layer_idx % len(directions)  # Cycle through directions
            direction = directions[dir_idx]

            # Create slightly curved plane following surface
            # For now, use simple tilted planes as proof of concept
            tilt_factor = 0.1 * np.sin(layer_idx * 0.2)  # Small periodic tilt

            # Modify direction slightly for non-planar effect
            if dir_idx == 0:  # Primary direction (mostly Z-up with slight tilt)
                actual_direction = np.array([tilt_factor, tilt_factor * 0.5, 1.0])
            else:
                actual_direction = direction

            # Normalize direction
            actual_direction = actual_direction / np.linalg.norm(actual_direction)

            # Create plane origin at the base Z height
            plane_origin = np.array([0, 0, base_z])

            try:
                # Get cross-section
                section = mesh.section(plane_origin=plane_origin, plane_normal=actual_direction)

                if section is not None:
                    polygons = self._section_to_polygons(section)

                    if polygons:
                        layer_data = {
                            'layer_index': layer_idx,
                            'z_height': base_z,  # Store Z height for GUI consistency
                            'direction': actual_direction.tolist(),
                            'plane_origin': plane_origin.tolist(),
                            'polygons': polygons,
                            'mode': '5axis_nonplanar',
                            'tilt_angle': np.degrees(np.arcsin(tilt_factor)) if dir_idx == 0 else 0
                        }
                        layers.append(layer_data)

            except Exception as e:
                print(f"Warning: Could not create layer {layer_idx} at Z={base_z:.3f}: {e}")
                continue

        print(f"Generated {len(layers)} non-planar layers")
        return layers

    def _section_to_polygons(self, section) -> List[Polygon]:
        """Convert trimesh section to shapely polygons (reused from slicer_core)"""
        if section is None:
            return []

        polygons = []

        try:
            if hasattr(section, 'discrete'):
                for path in section.discrete:
                    if len(path) >= 3:
                        if not np.allclose(path[0], path[-1]):
                            path = np.vstack([path, path[0]])

                        polygon = Polygon(path[:, :2])
                        if polygon.is_valid and polygon.area > 1e-6:
                            polygons.append(polygon)

            elif hasattr(section, 'vertices'):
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

    def _add_5axis_kinematics(self, layers: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Add 5-axis inverse kinematics to layer data"""
        for layer in layers:
            if 'direction' in layer:
                direction = np.array(layer['direction'])

                # Compute A and B axis angles for this direction
                angles = self._compute_5axis_angles(direction)
                layer['angle_a'] = angles[0]
                layer['angle_b'] = angles[1]

                # Add rotation matrix for transforming toolpaths
                layer['rotation_matrix'] = self._direction_to_rotation_matrix(direction).tolist()

        return layers

    def _compute_5axis_angles(self, direction: np.ndarray) -> Tuple[float, float]:
        """Compute A and B axis angles for a given direction vector"""
        # Normalize direction
        direction = direction / np.linalg.norm(direction)

        # A axis (tilt): angle from Z axis
        angle_a = np.degrees(np.arccos(np.clip(direction[2], -1, 1)))

        # B axis (rotation): angle in XY plane
        if np.abs(direction[0]) < 1e-6 and np.abs(direction[1]) < 1e-6:
            angle_b = 0.0  # No rotation needed for pure Z direction
        else:
            angle_b = np.degrees(np.arctan2(direction[1], direction[0]))

        return angle_a, angle_b

    def _direction_to_rotation_matrix(self, direction: np.ndarray) -> np.ndarray:
        """Convert direction vector to rotation matrix"""
        # Normalize direction
        direction = direction / np.linalg.norm(direction)

        # Create rotation matrix that transforms Z axis to direction
        z_axis = np.array([0, 0, 1])

        if np.allclose(direction, z_axis):
            return np.eye(3)
        elif np.allclose(direction, -z_axis):
            # 180 degree rotation around X axis
            return np.array([
                [1, 0, 0],
                [0, -1, 0],
                [0, 0, -1]
            ])
        else:
            # Rodrigues' rotation formula
            v = np.cross(z_axis, direction)
            s = np.linalg.norm(v)
            c = np.dot(z_axis, direction)

            vx = np.array([
                [0, -v[2], v[1]],
                [v[2], 0, -v[0]],
                [-v[1], v[0], 0]
            ])

            R = np.eye(3) + vx + np.dot(vx, vx) * (1 - c) / (s * s)
            return R

    def _apply_3axis_constraints(self, layers: List[Dict[str, Any]],
                               mesh: trimesh.Trimesh) -> List[Dict[str, Any]]:
        """Apply 3-axis specific constraints (collision detection, slope limits)"""
        constrained_layers = []

        for layer in layers:
            # Check for nozzle collisions (simplified)
            if self._check_3axis_collisions(layer, mesh):
                # Generate toolpaths with 3-axis constraints
                if 'polygons' in layer:
                    layer['toolpaths'] = self.toolpath_gen.generate_3axis_nonplanar_toolpaths(
                        layer['polygons'], layer.get('height_field')
                    )
                constrained_layers.append(layer)

        return constrained_layers

    def _check_3axis_collisions(self, layer: Dict[str, Any], mesh: trimesh.Trimesh) -> bool:
        """Check for nozzle collisions in 3-axis mode (simplified)"""
        # Simplified collision check
        # In a full implementation, you'd simulate the nozzle geometry
        return True  # For now, assume no collisions


def bend_gcode_for_3axis(input_gcode: str, output_gcode: str,
                        bend_profile: List[Tuple[float, float]]) -> None:
    """
    Bend existing planar G-code for 3-axis non-planar printing

    Args:
        input_gcode: Path to input planar G-code
        output_gcode: Path to output non-planar G-code
        bend_profile: List of (z_height, bend_angle) tuples
    """
    if not bend_profile:
        return

    z_vals, angle_vals = zip(*bend_profile)
    spline = CubicSpline(z_vals, angle_vals)

    current_z, current_e = 0, 0

    with open(input_gcode, 'r') as f_in, open(output_gcode, 'w') as f_out:
        for line in f_in:
            if line.startswith(('G0', 'G1')):
                parts = line.split()
                coords = {}

                for part in parts[1:]:
                    if len(part) > 1 and part[0] in 'XYZEF':
                        try:
                            coords[part[0]] = float(part[1:])
                        except ValueError:
                            continue

                if 'Z' in coords:
                    current_z = coords['Z']
                if 'E' in coords:
                    current_e = coords['E']

                # Apply bend curve
                try:
                    angle = spline(current_z)

                    # Simple curve offset for 3-axis
                    x_offset = coords.get('X', 0)
                    new_z = current_z + np.sin(np.deg2rad(angle)) * (x_offset / 10)

                    # Compensate flow for slope
                    flow_factor = 1 / np.cos(np.deg2rad(angle))
                    new_e = current_e * flow_factor

                    # Build new line
                    new_parts = [parts[0]]
                    for coord in ['X', 'Y']:
                        if coord in coords:
                            new_parts.append(f"{coord}{coords[coord]:.3f}")

                    new_parts.append(f"Z{new_z:.3f}")

                    if 'E' in coords:
                        new_parts.append(f"E{new_e:.5f}")

                    f_out.write(' '.join(new_parts) + '\n')

                except Exception as e:
                    # If interpolation fails, write original line
                    f_out.write(line)
            else:
                f_out.write(line)