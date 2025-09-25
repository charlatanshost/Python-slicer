"""
5-Axis Slicing Engine - Core implementation for non-planar and curved layer slicing
Supports traditional 3-axis fallback and advanced 5-axis curved layer generation
"""

import numpy as np
import math
from typing import List, Dict, Any, Tuple, Optional, Union
from dataclasses import dataclass
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation
import trimesh
from shapely.geometry import Polygon, LineString, Point
from shapely.ops import unary_union
import matplotlib.pyplot as plt

# Handle imports for both relative and direct usage
try:
    from ..kinematics.five_axis_kinematics import FiveAxisKinematics, MachineConfig, AdaptiveLayerHeight
except ImportError:
    # Fallback for direct usage
    import sys
    from pathlib import Path
    sys.path.append(str(Path(__file__).parent.parent))
    from kinematics.five_axis_kinematics import FiveAxisKinematics, MachineConfig, AdaptiveLayerHeight


@dataclass
class SliceParameters:
    """Parameters for 5-axis slicing operation"""
    layer_height: float = 0.2
    line_width: float = 0.4
    nozzle_diameter: float = 0.4
    print_speed: float = 60.0
    travel_speed: float = 150.0
    infill_density: float = 0.2
    infill_pattern: str = "gyroid"
    perimeter_count: int = 2
    top_layers: int = 3
    bottom_layers: int = 3
    support_overhang_angle: float = 45.0
    adaptive_layers: bool = False
    curved_layers: bool = True
    collision_avoidance: bool = True
    max_tilt_angle: float = 45.0
    # Non-planar slicing parameters
    nonplanar_mode: str = "Auto-Select"
    conic_center_x: float = 0.0
    conic_center_y: float = 0.0
    conic_mode: str = "outside"
    tilt_angle: float = 30.0
    tilt_axis: str = "x"


@dataclass
class LayerContour:
    """Represents a single contour in a layer"""
    points: np.ndarray  # Nx3 array of 3D points
    normals: np.ndarray  # Nx3 array of surface normals at each point
    is_perimeter: bool = True
    is_hole: bool = False
    extrusion_width: float = 0.4
    feed_rate: float = 60.0


@dataclass
class SliceLayer:
    """Represents a complete sliced layer"""
    layer_number: int
    z_height: float
    contours: List[LayerContour]
    infill_paths: List[LayerContour]
    support_paths: List[LayerContour]
    is_curved: bool = False
    surface_normal: np.ndarray = None


class FiveAxisSlicingEngine:
    """Advanced 5-axis slicing engine with curved layer support"""

    def __init__(self, kinematics: FiveAxisKinematics, parameters: SliceParameters):
        self.kinematics = kinematics
        self.params = parameters
        self.adaptive_height = AdaptiveLayerHeight(
            base_height=parameters.layer_height,
            min_height=0.05,
            max_height=0.4
        )
        self.mesh = None
        self.layers = []

    def slice_mesh(self, mesh: trimesh.Trimesh, slicing_mode: str = "5axis") -> List[SliceLayer]:
        """
        Main slicing function - generates layers based on slicing mode

        Args:
            mesh: Input 3D mesh to slice
            slicing_mode: "3axis", "3plus2", or "5axis"

        Returns:
            List of sliced layers with toolpaths
        """
        self.mesh = mesh
        self.layers = []

        print(f"Starting {slicing_mode} slicing...")
        print(f"Mesh: {len(mesh.vertices)} vertices, {len(mesh.faces)} faces")

        if slicing_mode == "3axis":
            return self._slice_3axis_traditional(mesh)
        elif slicing_mode == "3plus2":
            return self._slice_3plus2_indexed(mesh)
        elif slicing_mode == "5axis":
            return self._slice_5axis_curved(mesh)
        else:
            raise ValueError(f"Unknown slicing mode: {slicing_mode}")

    def _slice_3axis_traditional(self, mesh: trimesh.Trimesh) -> List[SliceLayer]:
        """Traditional 3-axis planar slicing"""
        print("Performing traditional 3-axis slicing...")

        # Get mesh bounds
        bounds = mesh.bounds
        z_min, z_max = bounds[0][2], bounds[1][2]

        # Generate layer heights
        if self.params.adaptive_layers:
            layer_heights = self._generate_adaptive_heights(mesh, z_min, z_max)
        else:
            layer_heights = np.arange(z_min + self.params.layer_height/2,
                                    z_max, self.params.layer_height)

        layers = []
        for i, z in enumerate(layer_heights):
            print(f"Processing layer {i+1}/{len(layer_heights)} at Z={z:.2f}mm")

            # Create horizontal cutting plane
            plane_origin = np.array([0, 0, z])
            plane_normal = np.array([0, 0, 1])  # Horizontal plane

            # Intersect mesh with plane
            contours = self._intersect_mesh_plane(mesh, plane_origin, plane_normal)

            if contours:
                # Generate perimeters and infill
                layer_contours = self._generate_perimeters(contours, plane_normal)
                infill_paths = self._generate_infill(contours, z, plane_normal)

                layer = SliceLayer(
                    layer_number=i,
                    z_height=z,
                    contours=layer_contours,
                    infill_paths=infill_paths,
                    support_paths=[],
                    is_curved=False,
                    surface_normal=plane_normal
                )
                layers.append(layer)

        self.layers = layers
        return layers

    def _slice_3plus2_indexed(self, mesh: trimesh.Trimesh) -> List[SliceLayer]:
        """3+2 slicing with fixed rotary positions"""
        print("Performing 3+2 indexed slicing...")

        # Define indexed orientations (multiple fixed angles)
        orientations = [
            (0, 0),    # Horizontal
            (30, 0),   # 30° tilt
            (-30, 0),  # -30° tilt
            (0, 45),   # 45° rotation
            (0, -45),  # -45° rotation
        ]

        all_layers = []

        for orientation_idx, (a_angle, b_angle) in enumerate(orientations):
            print(f"Processing orientation {orientation_idx+1}/{len(orientations)}: A={a_angle}°, B={b_angle}°")

            # Create rotation matrix for this orientation
            rotation = Rotation.from_euler('xy', [a_angle, b_angle], degrees=True)
            plane_normal = rotation.apply([0, 0, 1])  # Rotated Z-axis

            # Find mesh extent in this direction
            projected_heights = np.dot(mesh.vertices, plane_normal)
            z_min, z_max = np.min(projected_heights), np.max(projected_heights)

            # Generate layers for this orientation
            layer_spacing = self.params.layer_height / np.cos(math.radians(max(abs(a_angle), abs(b_angle))))
            heights = np.arange(z_min + layer_spacing/2, z_max, layer_spacing)

            for i, h in enumerate(heights):
                plane_origin = h * plane_normal
                contours = self._intersect_mesh_plane(mesh, plane_origin, plane_normal)

                if contours:
                    layer_contours = self._generate_perimeters(contours, plane_normal)
                    infill_paths = self._generate_infill(contours, h, plane_normal)

                    layer = SliceLayer(
                        layer_number=len(all_layers),
                        z_height=h,
                        contours=layer_contours,
                        infill_paths=infill_paths,
                        support_paths=[],
                        is_curved=False,
                        surface_normal=plane_normal
                    )
                    all_layers.append(layer)

        self.layers = all_layers
        return all_layers

    def _slice_5axis_curved(self, mesh: trimesh.Trimesh) -> List[SliceLayer]:
        """Advanced 5-axis curved layer slicing using Bampy-inspired surface following"""
        print(f"Performing realistic 5-axis surface-following slicing...")

        try:
            # For 5-axis mode, ALWAYS use Bampy-inspired non-planar slicing
            # Only use planar slicing when explicitly selecting 3-axis mode
            print("Using Bampy-inspired surface-following slicing for 5-axis mode")
            return self._bampy_inspired_surface_slicing(mesh)
        except Exception as e:
            print(f"Bampy-inspired slicing failed: {e}")
            print("Falling back to safe 5-axis mode...")
            return self._safe_5axis_slicing(mesh)

    def _safe_5axis_slicing(self, mesh: trimesh.Trimesh) -> List[SliceLayer]:
        """Safe 5-axis slicing that combines traditional slicing with simple orientation changes"""
        print("Using safe 5-axis slicing mode...")

        try:
            # Use traditional 3-axis slicing but add simple 5-axis orientations
            layers = []
            bounds = mesh.bounds
            z_min, z_max = bounds[0][2], bounds[1][2]

            # Calculate number of layers
            total_height = z_max - z_min
            num_layers = max(1, int(total_height / self.params.layer_height))
            num_layers = min(num_layers, 100)  # Limit for safety

            print(f"Safe 5-axis slicing: generating {num_layers} layers")

            for layer_idx in range(num_layers):
                z_height = z_min + (layer_idx + 0.5) * self.params.layer_height

                try:
                    # Use the traditional intersection method for safety
                    plane_origin = np.array([0, 0, z_height])
                    plane_normal = np.array([0, 0, 1])
                    contours = self._intersect_mesh_plane(mesh, plane_origin, plane_normal)

                    if contours:
                        # Add simple 5-axis orientations (slight tilts for demo)
                        layer_contours = []
                        for contour_points in contours:
                            if len(contour_points) >= 3:
                                # Simple orientation: slight tilt based on layer height
                                tilt_angle = np.sin(layer_idx * 0.1) * 0.1  # Small oscillating tilt
                                normals = []
                                for _ in contour_points:
                                    normal = np.array([tilt_angle, 0, 1])
                                    normal = normal / np.linalg.norm(normal)
                                    normals.append(normal)

                                layer_contour = LayerContour(
                                    points=contour_points,
                                    normals=np.array(normals),
                                    is_perimeter=True,
                                    is_hole=False,
                                    extrusion_width=self.params.line_width,
                                    feed_rate=self.params.print_speed
                                )
                                layer_contours.append(layer_contour)

                        if layer_contours:
                            layer = SliceLayer(
                                layer_number=layer_idx,
                                z_height=z_height,
                                contours=layer_contours,
                                infill_paths=[],  # Skip infill for simplicity
                                support_paths=[],
                                is_curved=True,
                                surface_normal=np.array([0, 0, 1])
                            )
                            layers.append(layer)

                except Exception as e:
                    print(f"Error processing layer {layer_idx}: {e}")
                    continue

            print(f"Safe 5-axis slicing completed: {len(layers)} layers")
            return layers

        except Exception as e:
            print(f"Safe 5-axis slicing failed: {e}")
            # Final fallback to simple layers
            return self._simple_fallback_layers(mesh)

    def _bampy_inspired_surface_slicing(self, mesh: trimesh.Trimesh) -> List[SliceLayer]:
        """
        Improved Bampy-inspired non-planar slicing: Generate curved layers by offsetting mesh surfaces along normals,
        then sample contours on those offsets. Confines to mesh by clipping extraneous points.
        """
        print("Starting improved Bampy-inspired surface-following slicing...")

        layers = []
        bounds = mesh.bounds
        z_min, z_max = bounds[0][2], bounds[1][2]
        total_height = z_max - z_min
        num_layers = max(1, int(total_height / self.params.layer_height))
        num_layers = min(num_layers, 1000)  # Safety limit, adjustable

        print(f"Generating {num_layers} curved layers from Z={z_min:.2f} to {z_max:.2f}")

        # Sample mesh vertices/normals once for efficiency (use ~10% or fixed count)
        sample_count = min(5000, len(mesh.vertices) // 5)  # Balance detail vs. speed
        sample_indices = np.random.choice(len(mesh.vertices), size=sample_count, replace=False)
        base_vertices = mesh.vertices[sample_indices]
        base_normals = mesh.vertex_normals[sample_indices]

        consecutive_failures = 0
        max_consecutive_failures = 20

        for layer_idx in range(num_layers):
            if consecutive_failures > max_consecutive_failures:
                print(f"Stopping due to {consecutive_failures} failures.")
                break

            offset_distance = layer_idx * self.params.layer_height

            try:
                # Offset sampled points along normals for curved "surface" at this layer
                offset_points = base_vertices + base_normals * offset_distance

                # Confine: Filter points inside original mesh (using ray casting or contains)
                inside_mask = mesh.contains(offset_points)  # True if point is inside mesh volume
                if np.sum(inside_mask) < 3:
                    print(f"Layer {layer_idx}: Too few confined points, skipping.")
                    consecutive_failures += 1
                    continue

                confined_points = offset_points[inside_mask]
                confined_normals = base_normals[inside_mask]

                # Generate contours from offset point cloud (clustered hulls for curved paths)
                layer_contours = self._generate_curved_contours_from_points(confined_points, confined_normals)

                if not layer_contours:
                    consecutive_failures += 1
                    continue

                consecutive_failures = 0

                # Enhance with surface orientations (now on curved paths)
                enhanced_contours = self._add_surface_orientations(mesh, layer_contours, offset_distance)  # Note: z_height -> offset_distance

                # Infill (curved, confined)
                infill_paths = []
                if self.params.infill_density > 0 and layer_idx % 2 == 0:  # Every other for speed
                    infill_paths = self._generate_layer_infill(layer_contours, offset_distance)  # Adapt to use offset_distance

                layer = SliceLayer(
                    layer_number=layer_idx,
                    z_height=z_min + offset_distance,  # Average Z, but layer is curved
                    contours=enhanced_contours,
                    infill_paths=infill_paths,
                    support_paths=[],
                    is_curved=True,
                    surface_normal=np.mean(confined_normals, axis=0) if len(confined_normals) > 0 else np.array([0, 0, 1])
                )
                layers.append(layer)

                if layer_idx % 50 == 0:
                    print(f"Processed layer {layer_idx}/{num_layers} with {len(layer_contours)} curved contours")

            except Exception as e:
                print(f"Layer {layer_idx} error: {e}")
                consecutive_failures += 1
                continue

        if not layers:
            print("No layers generated; falling back.")
            return self._simple_fallback_layers(mesh)

        print(f"Generated {len(layers)} curved layers, {sum(1 for l in layers if l.contours)} with contours.")
        return layers

    def _slice_mesh_at_height(self, mesh: trimesh.Trimesh, z_height: float) -> List[np.ndarray]:
        """Slice the mesh at a specific Z height using traditional slicing"""
        contours = []

        try:
            # Create slicing plane
            plane_origin = np.array([0, 0, z_height])
            plane_normal = np.array([0, 0, 1])

            # Use trimesh's built-in section method with error handling
            try:
                slice_2d = mesh.section(plane_origin=plane_origin, plane_normal=plane_normal)
            except Exception as e:
                print(f"Error during mesh.section at z={z_height}: {e}")
                return contours

            if slice_2d is None:
                return contours

            # Method 1: Use the simplest approach first - convert to 2D and get vertices
            try:
                if hasattr(slice_2d, 'to_2D'):
                    # Convert to 2D representation
                    slice_2d_planar = slice_2d.to_2D()
                    if hasattr(slice_2d_planar, 'vertices') and len(slice_2d_planar.vertices) >= 3:
                        vertices_2d = slice_2d_planar.vertices
                        # Convert 2D vertices back to 3D at the slice height
                        points_3d = np.column_stack([vertices_2d, np.full(len(vertices_2d), z_height)])
                        contours.append(points_3d)
                        return contours
            except Exception as e:
                pass  # Try other methods

            # Method 2: Extract from entities (more robust)
            try:
                if hasattr(slice_2d, 'entities') and slice_2d.entities:
                    for entity in slice_2d.entities:
                        try:
                            if hasattr(entity, 'discrete') and hasattr(slice_2d, 'vertices'):
                                # Get discrete points along the path
                                points_2d = entity.discrete(slice_2d.vertices)
                                if len(points_2d) >= 3:
                                    points_3d = np.column_stack([points_2d, np.full(len(points_2d), z_height)])
                                    contours.append(points_3d)
                        except Exception as e:
                            continue
            except Exception as e:
                pass

            # Method 3: Use vertices directly if 2D
            try:
                if not contours and hasattr(slice_2d, 'vertices') and len(slice_2d.vertices) >= 3:
                    vertices = slice_2d.vertices
                    if vertices.shape[1] == 2:  # 2D vertices
                        points_3d = np.column_stack([vertices, np.full(len(vertices), z_height)])
                        contours.append(points_3d)
                    elif vertices.shape[1] == 3:  # 3D vertices at roughly the same Z
                        # Filter vertices that are close to our slice height
                        z_tolerance = self.params.layer_height * 0.1
                        mask = np.abs(vertices[:, 2] - z_height) < z_tolerance
                        if np.any(mask):
                            filtered_vertices = vertices[mask]
                            if len(filtered_vertices) >= 3:
                                contours.append(filtered_vertices)
            except Exception as e:
                pass

            # Method 4: Try discrete method on the path itself
            try:
                if not contours and hasattr(slice_2d, 'discrete'):
                    discrete_points = slice_2d.discrete()
                    if len(discrete_points) >= 3:
                        if discrete_points.shape[1] == 2:
                            points_3d = np.column_stack([discrete_points, np.full(len(discrete_points), z_height)])
                            contours.append(points_3d)
                        elif discrete_points.shape[1] == 3:
                            contours.append(discrete_points)
            except Exception as e:
                pass

            # Method 5: Fallback to manual intersection if all else fails
            if not contours:
                try:
                    intersections = self._intersect_mesh_plane(mesh, plane_origin, plane_normal)
                    if intersections:
                        for intersection in intersections:
                            if len(intersection) >= 3:
                                contours.append(intersection)
                except Exception as e:
                    pass

        except Exception as e:
            # Final fallback - try the manual intersection method
            try:
                plane_origin = np.array([0, 0, z_height])
                plane_normal = np.array([0, 0, 1])
                intersections = self._intersect_mesh_plane(mesh, plane_origin, plane_normal)
                if intersections:
                    contours.extend(intersections)
            except Exception:
                pass

        return contours

    def _generate_curved_contours_from_points(self, points: np.ndarray, normals: np.ndarray) -> List[np.ndarray]:
        """Generate curved contours from offset point cloud using clustering and convex hulls."""
        from sklearn.cluster import DBSCAN
        from scipy.spatial import ConvexHull

        contours = []

        if len(points) < 3:
            return contours

        # Cluster points to separate disjoint regions (eps based on nozzle size)
        clustering = DBSCAN(eps=self.params.nozzle_diameter * 2, min_samples=5)
        labels = clustering.fit_predict(points)

        for label in np.unique(labels):
            if label == -1:  # Noise
                continue

            cluster_points = points[labels == label]
            if len(cluster_points) < 3:
                continue

            # Compute 3D convex hull for curved contour (simplified; project to local tangent plane for better results)
            try:
                hull = ConvexHull(cluster_points)
                hull_points = cluster_points[hull.vertices]
                # Close loop (duplicate first point)
                hull_points = np.vstack([hull_points, hull_points[0:1]])
                contours.append(hull_points)
            except Exception as e:
                print(f"Hull error: {e}; using raw cluster.")
                contours.append(cluster_points[:min(100, len(cluster_points))])  # Limit for speed

        return contours

    def _add_surface_orientations(self, mesh: trimesh.Trimesh, layer_contours: List[np.ndarray], offset_distance: float) -> List[LayerContour]:
        """Add surface-following orientations; improved blending and confinement check."""
        enhanced_contours = []

        for contour_points in layer_contours:
            if len(contour_points) < 3:
                continue

            # Batch nearest surface points/normals
            closest_points, distances, face_indices = mesh.nearest.on_surface(contour_points)
            contour_normals = []

            for i, face_idx in enumerate(face_indices):
                if face_idx < len(mesh.face_normals):
                    normal = mesh.face_normals[face_idx].copy()
                    if normal[2] < 0:
                        normal = -normal

                    # Blend for printability (limit angle)
                    angle_from_vertical = np.arccos(np.clip(normal[2], 0, 1))
                    if angle_from_vertical > np.radians(45):  # Confine tilt (adjustable)
                        blend_factor = (angle_from_vertical - np.radians(45)) / np.radians(45)
                        normal = (1 - blend_factor) * normal + blend_factor * np.array([0, 0, 1])
                        normal /= np.linalg.norm(normal)

                    # Confinement: Ray-cast along normal to check if it stays in mesh
                    ray_origin = contour_points[i] + normal * 0.01  # Slight offset
                    ray_dir = normal
                    hits = mesh.ray.intersects_any(ray_origin.reshape(1, -1), ray_dir.reshape(1, -1))
                    if hits:  # Collision detected; adjust to vertical
                        normal = np.array([0, 0, 1])

                    contour_normals.append(normal)
                else:
                    contour_normals.append(np.array([0, 0, 1]))

            # Smooth normals along contour for less jerky motion
            smoothed_normals = self._smooth_normal_transitions(contour_normals)  # Your existing method

            enhanced_contour = LayerContour(
                points=contour_points,
                normals=np.array(smoothed_normals),
                is_perimeter=True,
                is_hole=False,
                extrusion_width=self.params.line_width,
                feed_rate=self.params.print_speed
            )
            enhanced_contours.append(enhanced_contour)

        return enhanced_contours

    def _generate_layer_infill(self, layer_contours: List[np.ndarray], z_height: float) -> List[LayerContour]:
        """Generate simple infill for a layer"""
        infill_paths = []

        if not layer_contours or self.params.infill_density <= 0:
            return infill_paths

        try:
            # Find the bounding box of all contours
            all_points = np.vstack(layer_contours)
            bounds = np.array([all_points.min(axis=0), all_points.max(axis=0)])

            x_min, x_max = bounds[0][0], bounds[1][0]
            y_min, y_max = bounds[0][1], bounds[1][1]

            # Calculate infill spacing
            infill_spacing = self.params.line_width / self.params.infill_density

            # Generate simple parallel lines
            y_positions = np.arange(y_min, y_max, infill_spacing)

            for y_pos in y_positions:
                # Create horizontal infill line
                line_points = np.array([
                    [x_min, y_pos, z_height],
                    [x_max, y_pos, z_height]
                ])

                # Simple vertical normals for infill
                line_normals = np.array([
                    [0, 0, 1],
                    [0, 0, 1]
                ])

                infill_contour = LayerContour(
                    points=line_points,
                    normals=line_normals,
                    is_perimeter=False,
                    is_hole=False,
                    extrusion_width=self.params.line_width,
                    feed_rate=self.params.print_speed * 0.8
                )
                infill_paths.append(infill_contour)

        except Exception as e:
            print(f"Infill generation failed: {e}")

        return infill_paths

    def _identify_printable_surfaces_fast(self, mesh: trimesh.Trimesh) -> List[int]:
        """Fast identification of printable surfaces with limits"""
        printable_faces = []
        face_normals = mesh.face_normals
        max_overhang_angle = np.radians(45)  # 45 degrees

        # Limit number of faces to check to prevent lockup
        max_faces_to_check = min(1000, len(face_normals))

        for i in range(max_faces_to_check):
            normal = face_normals[i]
            # Calculate angle from vertical (z-axis)
            angle_from_vertical = np.arccos(np.abs(normal[2]))

            if angle_from_vertical <= max_overhang_angle:
                printable_faces.append(i)

        return printable_faces

    def _group_surfaces_fast(self, mesh: trimesh.Trimesh, printable_faces: List[int]) -> List[Dict]:
        """Fast surface grouping with limits to prevent lockup"""
        if not printable_faces or len(printable_faces) > 500:
            # If too many faces, just create one big region
            if printable_faces:
                return [{
                    'faces': printable_faces[:100],  # Limit to first 100 faces
                    'center': np.mean(mesh.vertices[mesh.faces[printable_faces[:100]].flatten()], axis=0)
                }]
            return []

        # Simplified grouping - just take first few faces as regions
        regions = []
        faces_per_region = max(1, len(printable_faces) // 3)  # Divide into max 3 regions

        for i in range(0, len(printable_faces), faces_per_region):
            region_faces = printable_faces[i:i + faces_per_region]
            if len(region_faces) >= 3:
                try:
                    center = np.mean(mesh.vertices[mesh.faces[region_faces].flatten()], axis=0)
                    regions.append({
                        'faces': region_faces,
                        'center': center
                    })
                except Exception:
                    continue

            if len(regions) >= 3:  # Limit to 3 regions max
                break

        return regions

    def _generate_surface_following_layers_fast(self, mesh: trimesh.Trimesh, region: Dict, region_idx: int) -> List[SliceLayer]:
        """Fast layer generation with limits"""
        region_faces = region['faces']
        region_center = region['center']

        layers = []

        # Limit number of faces to process
        max_faces = min(20, len(region_faces))
        region_faces = region_faces[:max_faces]

        # Get vertices and normals for this region (limited)
        region_vertices = []
        region_normals = []

        for face_idx in region_faces[:max_faces]:
            try:
                face = mesh.faces[face_idx]
                face_vertices = mesh.vertices[face]
                face_normal = mesh.face_normals[face_idx]

                # Only take 1 vertex per face to reduce complexity
                region_vertices.append(face_vertices[0])
                region_normals.append(face_normal)
            except Exception:
                continue

        if not region_vertices:
            return layers

        region_vertices = np.array(region_vertices)
        region_normals = np.array(region_normals)

        # Generate fewer layers (max 5 per region)
        num_layers = min(5, max(1, int(np.ptp(region_vertices[:, 2]) / self.params.layer_height)))

        for layer_offset in range(num_layers):
            try:
                offset_distance = self.params.layer_height * layer_offset

                # Create simplified offset surface points
                offset_points = region_vertices + region_normals * offset_distance

                # Generate simple contours (no complex mesh operations)
                contours = self._generate_simple_contours(offset_points)

                if contours:
                    # Create simple toolpaths without complex collision detection
                    layer_contours = self._generate_simple_perimeters(contours, region_normals)
                    infill_paths = []  # Skip infill for speed

                    layer = SliceLayer(
                        layer_number=region_idx * 100 + layer_offset,
                        z_height=region_center[2] + offset_distance,
                        contours=layer_contours,
                        infill_paths=infill_paths,
                        support_paths=[],
                        is_curved=True,
                        surface_normal=np.mean(region_normals, axis=0) if len(region_normals) > 0 else np.array([0, 0, 1])
                    )
                    layers.append(layer)

            except Exception as e:
                print(f"Failed to generate layer {layer_offset} for region {region_idx}: {e}")
                continue

        return layers

    def _generate_simple_contours(self, surface_points: np.ndarray) -> List[np.ndarray]:
        """Generate simple contours without complex mesh operations"""
        if len(surface_points) < 3:
            return []

        try:
            # Simple convex hull approach
            from scipy.spatial import ConvexHull
            hull = ConvexHull(surface_points[:, :2])  # 2D convex hull
            hull_points_2d = surface_points[hull.vertices]

            # Close the contour
            contour_points = np.vstack([hull_points_2d, hull_points_2d[0:1]])
            return [contour_points]
        except Exception:
            # Ultimate fallback - just use the points as-is
            return [surface_points[:min(len(surface_points), 10)]]

    def _generate_simple_perimeters(self, contours: List[np.ndarray], surface_normals: np.ndarray) -> List[LayerContour]:
        """Generate simple perimeter toolpaths without collision detection"""
        layer_contours = []

        for contour_points in contours:
            if len(contour_points) < 3:
                continue

            # Use simple normals - just point upward with slight tilt
            simple_normals = []
            for i in range(len(contour_points)):
                if i < len(surface_normals):
                    base_normal = surface_normals[i]
                else:
                    base_normal = np.array([0, 0, 1])

                # Ensure it's a valid normal
                if np.linalg.norm(base_normal) > 0:
                    normal = base_normal / np.linalg.norm(base_normal)
                else:
                    normal = np.array([0, 0, 1])

                simple_normals.append(normal)

            layer_contour = LayerContour(
                points=contour_points,
                normals=np.array(simple_normals),
                is_perimeter=True,
                is_hole=False,
                extrusion_width=self.params.line_width,
                feed_rate=self.params.print_speed
            )
            layer_contours.append(layer_contour)

        return layer_contours

    def _simple_fallback_layers(self, mesh: trimesh.Trimesh) -> List[SliceLayer]:
        """Simple fallback when Bampy method fails"""
        print("Using simple fallback layering")

        layers = []
        bounds = mesh.bounds
        z_min, z_max = bounds[0][2], bounds[1][2]

        # Create just a few simple layers
        num_layers = min(10, max(1, int((z_max - z_min) / self.params.layer_height)))

        for i in range(num_layers):
            z_height = z_min + (i + 0.5) * self.params.layer_height

            # Create a simple rectangular contour
            x_min, x_max = bounds[0][0], bounds[1][0]
            y_min, y_max = bounds[0][1], bounds[1][1]

            # Simple square contour
            contour_points = np.array([
                [x_min, y_min, z_height],
                [x_max, y_min, z_height],
                [x_max, y_max, z_height],
                [x_min, y_max, z_height],
                [x_min, y_min, z_height]  # Close the loop
            ])

            # Simple upward-pointing normals
            normals = np.array([[0, 0, 1]] * len(contour_points))

            layer_contour = LayerContour(
                points=contour_points,
                normals=normals,
                is_perimeter=True,
                is_hole=False,
                extrusion_width=self.params.line_width,
                feed_rate=self.params.print_speed
            )

            layer = SliceLayer(
                layer_number=i,
                z_height=z_height,
                contours=[layer_contour],
                infill_paths=[],
                support_paths=[],
                is_curved=False,
                surface_normal=np.array([0, 0, 1])
            )
            layers.append(layer)

        return layers

    def _identify_printable_surfaces(self, mesh: trimesh.Trimesh) -> List[int]:
        """Identify faces that can be printed without support (Bampy concept)"""
        printable_faces = []

        # Get face normals
        face_normals = mesh.face_normals

        # Consider faces with normals pointing generally upward as printable
        # Allow some overhang (up to 45 degrees from vertical)
        max_overhang_angle = np.radians(45)  # 45 degrees

        for i, normal in enumerate(face_normals):
            # Calculate angle from vertical (z-axis)
            angle_from_vertical = np.arccos(np.abs(normal[2]))

            if angle_from_vertical <= max_overhang_angle:
                printable_faces.append(i)

        return printable_faces

    def _group_surfaces_into_regions(self, mesh: trimesh.Trimesh, printable_faces: List[int]) -> List[Dict]:
        """Group connected printable faces into continuous surface regions"""
        if not printable_faces:
            return []

        # Get face adjacency information
        face_adjacency = mesh.face_adjacency
        adjacent_faces = {}

        # Build adjacency map for printable faces only
        for face_id in printable_faces:
            adjacent_faces[face_id] = []

        for edge in face_adjacency:
            face1, face2 = edge
            if face1 in adjacent_faces and face2 in adjacent_faces:
                adjacent_faces[face1].append(face2)
                adjacent_faces[face2].append(face1)

        # Group connected faces using DFS
        visited = set()
        regions = []

        for face_id in printable_faces:
            if face_id not in visited:
                # Start a new region
                region_faces = []
                stack = [face_id]

                while stack:
                    current_face = stack.pop()
                    if current_face not in visited:
                        visited.add(current_face)
                        region_faces.append(current_face)

                        # Add adjacent faces to stack
                        for adj_face in adjacent_faces.get(current_face, []):
                            if adj_face not in visited:
                                stack.append(adj_face)

                if len(region_faces) >= 3:  # Only consider regions with multiple faces
                    regions.append({
                        'faces': region_faces,
                        'center': np.mean(mesh.vertices[mesh.faces[region_faces].flatten()], axis=0)
                    })

        return regions

    def _generate_surface_following_layers(self, mesh: trimesh.Trimesh, region: Dict, region_idx: int) -> List[SliceLayer]:
        """Generate layers that follow the surface geometry of a region"""
        region_faces = region['faces']
        region_center = region['center']

        layers = []

        # Get vertices and normals for this region
        region_vertices = []
        region_normals = []

        for face_idx in region_faces:
            face = mesh.faces[face_idx]
            face_vertices = mesh.vertices[face]
            face_normal = mesh.face_normals[face_idx]

            region_vertices.extend(face_vertices)
            region_normals.extend([face_normal] * 3)  # Same normal for all vertices of face

        region_vertices = np.array(region_vertices)
        region_normals = np.array(region_normals)

        # Generate offset layers following the surface
        num_layers = max(1, int(np.ptp(region_vertices[:, 2]) / self.params.layer_height))
        num_layers = min(num_layers, 20)  # Limit for performance

        for layer_offset in range(num_layers):
            offset_distance = self.params.layer_height * layer_offset

            # Create offset surface points
            offset_points = region_vertices + region_normals * offset_distance

            # Generate contours by projecting onto offset surface
            contours = self._generate_realistic_contours(mesh, offset_points, region_normals, offset_distance)

            if contours:
                # Create realistic toolpaths with collision avoidance
                layer_contours = self._generate_collision_aware_perimeters(contours, region_normals, mesh, offset_distance)
                infill_paths = self._generate_surface_conforming_infill(contours, offset_points, region_normals)

                layer = SliceLayer(
                    layer_number=region_idx * 100 + layer_offset,  # Unique layer numbering
                    z_height=region_center[2] + offset_distance,
                    contours=layer_contours,
                    infill_paths=infill_paths,
                    support_paths=[],
                    is_curved=True,
                    surface_normal=np.mean(region_normals, axis=0)
                )
                layers.append(layer)

        return layers

    def _generate_realistic_contours(self, mesh: trimesh.Trimesh, surface_points: np.ndarray,
                                   surface_normals: np.ndarray, offset_distance: float) -> List[np.ndarray]:
        """Generate realistic contours following surface geometry"""
        contours = []

        try:
            # Use mesh cross-sections at the offset surface level
            # This is more realistic than arbitrary point clustering

            # Find the average Z level for this offset
            avg_z = np.mean(surface_points[:, 2])

            # Create multiple parallel slicing planes around this level
            slice_levels = [avg_z - self.params.layer_height/2, avg_z, avg_z + self.params.layer_height/2]

            for z_level in slice_levels:
                try:
                    # Slice mesh at this level
                    plane_origin = np.array([0, 0, z_level])
                    plane_normal = np.array([0, 0, 1])

                    # Get 2D slice
                    slice_2d = mesh.section(plane_origin=plane_origin, plane_normal=plane_normal)

                    if slice_2d is not None:
                        # Convert 2D slice back to 3D points
                        if hasattr(slice_2d, 'entities'):
                            for entity in slice_2d.entities:
                                if hasattr(entity, 'points'):
                                    points_2d = entity.points(slice_2d.vertices)
                                    if len(points_2d) >= 3:
                                        # Convert to 3D with proper Z coordinate
                                        points_3d = np.column_stack([points_2d, np.full(len(points_2d), z_level)])
                                        contours.append(points_3d)

                except Exception as e:
                    print(f"Slice generation failed at z={z_level}: {e}")
                    continue

            # If no good slices found, create simplified contour from surface points
            if not contours and len(surface_points) >= 3:
                # Create convex hull as fallback
                try:
                    from scipy.spatial import ConvexHull
                    hull = ConvexHull(surface_points[:, :2])  # 2D convex hull
                    hull_points = surface_points[hull.vertices]
                    contours.append(hull_points)
                except:
                    # Final fallback - use first few points
                    contours.append(surface_points[:min(len(surface_points), 10)])

        except Exception as e:
            print(f"Contour generation failed: {e}")

        return contours

    def _generate_collision_aware_perimeters(self, contours: List[np.ndarray], surface_normals: np.ndarray,
                                           mesh: trimesh.Trimesh, offset_distance: float) -> List[LayerContour]:
        """Generate perimeter toolpaths with collision avoidance (Bampy concept)"""
        layer_contours = []

        for contour_points in contours:
            if len(contour_points) < 3:
                continue

            # Calculate safe tool orientations considering collision avoidance
            safe_normals = []

            for i, point in enumerate(contour_points):
                # Start with surface normal
                if i < len(surface_normals):
                    base_normal = surface_normals[i]
                else:
                    base_normal = np.array([0, 0, 1])

                # Check for potential collisions and adjust normal if needed
                safe_normal = self._adjust_normal_for_collision_avoidance(point, base_normal, mesh)
                safe_normals.append(safe_normal)

            # Create smooth normal transitions to avoid jerky movements
            smoothed_normals = self._smooth_normal_transitions(safe_normals)

            layer_contour = LayerContour(
                points=contour_points,
                normals=np.array(smoothed_normals),
                is_perimeter=True,
                is_hole=False,
                extrusion_width=self.params.line_width,
                feed_rate=self.params.print_speed
            )
            layer_contours.append(layer_contour)

        return layer_contours

    def _adjust_normal_for_collision_avoidance(self, point: np.ndarray, normal: np.ndarray,
                                             mesh: trimesh.Trimesh) -> np.ndarray:
        """Adjust tool normal to avoid collisions with existing geometry"""
        # Simplified collision avoidance - tilt away from nearby geometry

        # Check if the normal would cause collision
        tool_length = 50.0  # Approximate tool length
        tool_tip = point + normal * tool_length

        # Cast ray in normal direction to check for collisions
        try:
            # Use mesh ray casting to detect potential collisions
            ray_origins = point.reshape(1, 3)
            ray_directions = normal.reshape(1, 3)

            locations, index_ray, index_tri = mesh.ray.intersects_location(
                ray_origins=ray_origins,
                ray_directions=ray_directions
            )

            # If intersection is too close, adjust normal
            if len(locations) > 0:
                closest_distance = np.min(np.linalg.norm(locations - point, axis=1))
                if closest_distance < tool_length * 0.8:
                    # Tilt normal away from collision
                    collision_direction = locations[0] - point
                    collision_direction = collision_direction / np.linalg.norm(collision_direction)

                    # Adjust normal to point away from collision
                    adjusted_normal = normal - 0.3 * collision_direction
                    adjusted_normal = adjusted_normal / np.linalg.norm(adjusted_normal)
                    return adjusted_normal

        except Exception:
            pass  # Use original normal if ray casting fails

        return normal

    def _smooth_normal_transitions(self, normals: List[np.ndarray]) -> List[np.ndarray]:
        """Smooth normal transitions to avoid jerky tool movements"""
        if len(normals) <= 1:
            return normals

        smoothed = []
        smoothing_factor = 0.3  # How much to smooth (0 = no smoothing, 1 = maximum smoothing)

        for i, normal in enumerate(normals):
            if i == 0 or i == len(normals) - 1:
                # Keep first and last normals unchanged
                smoothed.append(normal)
            else:
                # Average with neighboring normals
                prev_normal = normals[i-1]
                next_normal = normals[i+1]

                # Weighted average
                averaged = (1-smoothing_factor) * normal + smoothing_factor * 0.5 * (prev_normal + next_normal)
                averaged = averaged / np.linalg.norm(averaged)  # Normalize
                smoothed.append(averaged)

        return smoothed

    def _generate_surface_conforming_infill(self, contours: List[np.ndarray], surface_points: np.ndarray,
                                          surface_normals: np.ndarray) -> List[LayerContour]:
        """Generate infill that conforms to surface geometry"""
        infill_paths = []

        if self.params.infill_density <= 0:
            return infill_paths

        # Use simpler, more realistic infill for surface-following layers
        for contour_points in contours:
            if len(contour_points) < 3:
                continue

            # Create simple zigzag infill within contour bounds
            bounds = np.array([contour_points.min(axis=0), contour_points.max(axis=0)])

            infill_spacing = self.params.line_width / self.params.infill_density
            x_min, x_max = bounds[0][0], bounds[1][0]
            y_min, y_max = bounds[0][1], bounds[1][1]

            # Generate fewer, more realistic infill lines
            y_positions = np.arange(y_min, y_max, infill_spacing * 2)  # Wider spacing for realism

            for y_pos in y_positions[:5]:  # Limit infill lines for realism
                x_points = [x_min, x_max]
                infill_points = []
                infill_normals = []

                for x_pos in x_points:
                    # Find surface height at this position
                    point_2d = np.array([x_pos, y_pos])

                    # Find closest surface point
                    distances = np.linalg.norm(surface_points[:, :2] - point_2d, axis=1)
                    closest_idx = np.argmin(distances)

                    z_pos = surface_points[closest_idx][2]
                    normal = surface_normals[closest_idx] if closest_idx < len(surface_normals) else np.array([0, 0, 1])

                    infill_points.append([x_pos, y_pos, z_pos])
                    infill_normals.append(normal)

                if len(infill_points) >= 2:
                    infill_contour = LayerContour(
                        points=np.array(infill_points),
                        normals=np.array(infill_normals),
                        is_perimeter=False,
                        is_hole=False,
                        extrusion_width=self.params.line_width,
                        feed_rate=self.params.print_speed * 0.8
                    )
                    infill_paths.append(infill_contour)

        return infill_paths

    def _sort_layers_by_build_order(self, layers: List[SliceLayer]) -> List[SliceLayer]:
        """Sort layers by build order considering overhangs and dependencies"""
        # Simple sorting by Z height for now
        # In a full Bampy implementation, this would consider support dependencies
        return sorted(layers, key=lambda layer: layer.z_height)

    def _generate_conic_surfaces(self, mesh: trimesh.Trimesh) -> List[Dict]:
        """Generate conic slicing surfaces for non-planar slicing"""
        print(f"Generating conic surfaces with center=({self.params.conic_center_x}, {self.params.conic_center_y}), mode={self.params.conic_mode}")

        surfaces = []
        bounds = mesh.bounds
        z_min, z_max = bounds[0][2], bounds[1][2]
        layer_count = int((z_max - z_min) / self.params.layer_height)

        # Limit layers for performance
        layer_count = min(layer_count, 30)

        for i in range(layer_count):
            z_level = z_min + (i + 0.5) * self.params.layer_height

            # Create conic surface at this level
            # Generate points in a cone shape
            center_x, center_y = self.params.conic_center_x, self.params.conic_center_y

            # Create surface points in a cone pattern
            angles = np.linspace(0, 2*np.pi, 32)
            radii = np.linspace(5, 50, 16)  # Expand cone outward

            surface_points = []
            surface_normals = []

            for radius in radii:
                for angle in angles:
                    x = center_x + radius * np.cos(angle)
                    y = center_y + radius * np.sin(angle)

                    # Calculate cone height based on mode
                    if self.params.conic_mode == "outside":
                        cone_z = z_level + radius * 0.1  # Cone expands upward
                    else:  # inside
                        cone_z = z_level - radius * 0.1  # Cone contracts inward

                    surface_points.append([x, y, cone_z])

                    # Calculate normal for conic surface
                    if self.params.conic_mode == "outside":
                        normal = np.array([np.cos(angle), np.sin(angle), 0.1])
                    else:
                        normal = np.array([-np.cos(angle), -np.sin(angle), -0.1])

                    normal = normal / np.linalg.norm(normal)
                    surface_normals.append(normal)

            if surface_points:
                surfaces.append({
                    'points': np.array(surface_points),
                    'normals': np.array(surface_normals),
                    'mean_height': z_level,
                    'orientation': np.array([0, 0, 1]),  # Will be modified by surface normals
                    'surface_type': 'conic'
                })

        return surfaces

    def _generate_tilted_surfaces(self, mesh: trimesh.Trimesh) -> List[Dict]:
        """Generate tilted slicing surfaces for non-planar slicing"""
        print(f"Generating tilted surfaces with angle={self.params.tilt_angle}°, axis={self.params.tilt_axis}")

        surfaces = []
        bounds = mesh.bounds
        z_min, z_max = bounds[0][2], bounds[1][2]
        layer_count = int((z_max - z_min) / self.params.layer_height)

        # Limit layers for performance
        layer_count = min(layer_count, 30)

        # Convert tilt angle to radians
        tilt_rad = np.radians(self.params.tilt_angle)

        for i in range(layer_count):
            base_z = z_min + (i + 0.5) * self.params.layer_height

            # Create tilted plane surface
            x_range = np.linspace(bounds[0][0], bounds[1][0], 20)
            y_range = np.linspace(bounds[0][1], bounds[1][1], 20)

            surface_points = []
            surface_normals = []

            for x in x_range:
                for y in y_range:
                    # Calculate tilted z coordinate
                    if self.params.tilt_axis == "x":
                        z = base_z + (x - bounds[0][0]) * np.tan(tilt_rad)
                        normal = np.array([-np.sin(tilt_rad), 0, np.cos(tilt_rad)])
                    else:  # y axis
                        z = base_z + (y - bounds[0][1]) * np.tan(tilt_rad)
                        normal = np.array([0, -np.sin(tilt_rad), np.cos(tilt_rad)])

                    surface_points.append([x, y, z])
                    surface_normals.append(normal)

            if surface_points:
                surfaces.append({
                    'points': np.array(surface_points),
                    'normals': np.array(surface_normals),
                    'mean_height': base_z,
                    'orientation': surface_normals[0] if surface_normals else np.array([0, 0, 1]),
                    'surface_type': 'tilted'
                })

        return surfaces

    def _generate_adaptive_curved_surfaces(self, mesh: trimesh.Trimesh, analysis: Dict) -> List[Dict]:
        """Generate adaptive curved surfaces based on mesh geometry analysis"""
        print("Generating adaptive curved surfaces based on mesh geometry")

        # Use the original curved surface generation but enhanced
        surfaces = []
        bounds = mesh.bounds
        z_min, z_max = bounds[0][2], bounds[1][2]
        layer_count = int((z_max - z_min) / self.params.layer_height)

        # Limit layers for performance
        layer_count = min(layer_count, 30)

        for i in range(layer_count):
            offset_distance = self.params.layer_height * i

            # Sample points on mesh surface and offset by normals
            sample_count = min(1000, len(mesh.vertices)//10)
            if sample_count < 100:
                sample_count = len(mesh.vertices)

            sample_indices = np.random.choice(len(mesh.vertices), size=sample_count, replace=False)
            surface_points = mesh.vertices[sample_indices]
            vertex_normals = mesh.vertex_normals[sample_indices]

            # Offset points along normals to create curved layer
            offset_points = surface_points + vertex_normals * offset_distance

            surfaces.append({
                'points': offset_points,
                'normals': vertex_normals,
                'mean_height': z_min + offset_distance,
                'orientation': np.mean(vertex_normals, axis=0),
                'surface_type': 'adaptive'
            })

        return surfaces

    def _generate_nonplanar_contours(self, mesh: trimesh.Trimesh, surface_points: np.ndarray,
                                   surface_normals: np.ndarray, surface_orientation: np.ndarray) -> List[np.ndarray]:
        """Generate contours that follow non-planar surfaces"""
        print("Generating non-planar contours following surface geometry")

        contours = []

        try:
            # Create a more sophisticated contour generation for non-planar surfaces
            # For now, use simplified approach with surface-following contours

            # Group surface points by proximity
            from sklearn.cluster import DBSCAN

            # Cluster surface points to create contour groups
            clustering = DBSCAN(eps=self.params.layer_height * 2, min_samples=3)
            clusters = clustering.fit_predict(surface_points)

            for cluster_id in np.unique(clusters):
                if cluster_id == -1:  # Skip noise
                    continue

                cluster_points = surface_points[clusters == cluster_id]
                cluster_normals = surface_normals[clusters == cluster_id]

                if len(cluster_points) >= 3:
                    # Sort points to create a contour path
                    # Simple approach: sort by angle around centroid
                    centroid = np.mean(cluster_points, axis=0)

                    # Project to 2D for sorting
                    relative_points = cluster_points - centroid
                    angles = np.arctan2(relative_points[:, 1], relative_points[:, 0])
                    sorted_indices = np.argsort(angles)

                    sorted_points = cluster_points[sorted_indices]

                    # Close the contour
                    contour_points = np.vstack([sorted_points, sorted_points[0:1]])
                    contours.append(contour_points)

        except Exception as e:
            print(f"Non-planar contour generation failed: {e}, using fallback")
            # Fallback to simple contours
            if len(surface_points) >= 3:
                contours.append(surface_points[:min(len(surface_points), 100)])

        print(f"Generated {len(contours)} non-planar contours")
        return contours

    def _generate_5axis_simultaneous_perimeters(self, contours: List[np.ndarray],
                                              surface_normals: np.ndarray,
                                              surface_orientation: np.ndarray) -> List[LayerContour]:
        """Generate 5-axis simultaneous perimeter toolpaths"""
        print("Generating 5-axis simultaneous perimeter toolpaths")

        layer_contours = []

        for contour_points in contours:
            if len(contour_points) < 3:
                continue

            # Calculate tool orientations for each point along the contour
            contour_normals = []

            for i, point in enumerate(contour_points):
                # Find closest surface normal
                if len(surface_normals) > i:
                    normal = surface_normals[i]
                else:
                    normal = surface_orientation

                # Ensure normal is unit vector
                if np.linalg.norm(normal) > 0:
                    normal = normal / np.linalg.norm(normal)
                else:
                    normal = np.array([0, 0, 1])

                contour_normals.append(normal)

            layer_contour = LayerContour(
                points=contour_points,
                normals=np.array(contour_normals),
                is_perimeter=True,
                is_hole=False,
                extrusion_width=self.params.line_width,
                feed_rate=self.params.print_speed
            )
            layer_contours.append(layer_contour)

        print(f"Generated {len(layer_contours)} 5-axis simultaneous perimeter paths")
        return layer_contours

    def _generate_5axis_simultaneous_infill(self, contours: List[np.ndarray],
                                          surface_points: np.ndarray,
                                          surface_normals: np.ndarray,
                                          surface_orientation: np.ndarray) -> List[LayerContour]:
        """Generate 5-axis simultaneous infill toolpaths"""
        print("Generating 5-axis simultaneous infill toolpaths")

        infill_paths = []

        if self.params.infill_density <= 0:
            return infill_paths

        try:
            # Generate infill lines that follow the surface curvature
            # Simplified approach for demonstration

            for contour_points in contours:
                if len(contour_points) < 3:
                    continue

                # Create infill lines within the contour area
                bounds = np.array([contour_points.min(axis=0), contour_points.max(axis=0)])

                # Calculate infill spacing
                infill_spacing = self.params.line_width / self.params.infill_density

                # Generate parallel infill lines following surface curvature
                x_min, x_max = bounds[0][0], bounds[1][0]
                y_min, y_max = bounds[0][1], bounds[1][1]

                # Create infill lines in X direction
                y_positions = np.arange(y_min, y_max, infill_spacing)

                for y_pos in y_positions:
                    # Create line points with surface-following Z coordinates
                    x_positions = np.linspace(x_min, x_max, 20)
                    infill_points = []
                    infill_normals = []

                    for x_pos in x_positions:
                        # Find closest surface point to determine Z and normal
                        query_point = np.array([x_pos, y_pos, 0])
                        distances = np.linalg.norm(surface_points[:, :2] - query_point[:2], axis=1)
                        closest_idx = np.argmin(distances)

                        if closest_idx < len(surface_points):
                            z_pos = surface_points[closest_idx][2]
                            normal = surface_normals[closest_idx] if closest_idx < len(surface_normals) else surface_orientation
                        else:
                            z_pos = bounds[0][2]
                            normal = surface_orientation

                        infill_points.append([x_pos, y_pos, z_pos])
                        infill_normals.append(normal)

                    if len(infill_points) >= 2:
                        infill_contour = LayerContour(
                            points=np.array(infill_points),
                            normals=np.array(infill_normals),
                            is_perimeter=False,
                            is_hole=False,
                            extrusion_width=self.params.line_width,
                            feed_rate=self.params.print_speed * 0.8  # Slightly slower for infill
                        )
                        infill_paths.append(infill_contour)

        except Exception as e:
            print(f"5-axis infill generation failed: {e}")

        print(f"Generated {len(infill_paths)} 5-axis simultaneous infill paths")
        return infill_paths

    def _intersect_mesh_plane(self, mesh: trimesh.Trimesh,
                            plane_origin: np.ndarray,
                            plane_normal: np.ndarray) -> List[np.ndarray]:
        """Intersect mesh with a plane to get 2D contours"""
        try:
            # Use trimesh built-in plane intersection
            slice_2d = mesh.section(plane_origin=plane_origin,
                                  plane_normal=plane_normal)

            if slice_2d is None:
                return []

            # Convert to 3D contours using modern trimesh API
            contours = []

            # Check if it's a Path2D or Path3D object
            if hasattr(slice_2d, 'entities') and hasattr(slice_2d, 'vertices'):
                # This is a Path2D object, we need to convert to 3D
                for entity in slice_2d.entities:
                    if hasattr(entity, 'points'):
                        # Get points from the slice
                        points = slice_2d.vertices[entity.points]

                        # Check if points are already 3D or 2D
                        if points.shape[1] == 3:
                            # Already 3D points
                            contours.append(points)
                        elif points.shape[1] == 2:
                            # 2D points, need to convert to 3D
                            z_coord = np.dot(plane_origin, plane_normal)
                            points_3d = np.zeros((len(points), 3))
                            points_3d[:, :2] = points
                            points_3d[:, 2] = z_coord
                            contours.append(points_3d)
                        else:
                            print(f"Unexpected point dimension: {points.shape}")

            elif hasattr(slice_2d, 'entities'):
                # Try to extract paths directly
                for entity in slice_2d.entities:
                    if hasattr(entity, 'discrete'):
                        # Get discrete points from the path
                        points = entity.discrete(slice_2d.vertices)
                        contours.append(points)

            return contours

        except Exception as e:
            print(f"Plane intersection error: {e}")
            return []

    def _generate_perimeters(self, contours: List[np.ndarray],
                           surface_normal: np.ndarray) -> List[LayerContour]:
        """Generate perimeter toolpaths from contours"""
        layer_contours = []

        for contour_points in contours:
            if len(contour_points) < 3:
                continue

            # Generate multiple perimeters by offsetting inward
            current_contour = contour_points

            for perimeter_idx in range(self.params.perimeter_count):
                if len(current_contour) < 3:
                    break

                # Create normals for each point (simplified - all use surface normal)
                normals = np.tile(surface_normal, (len(current_contour), 1))

                layer_contour = LayerContour(
                    points=current_contour.copy(),
                    normals=normals,
                    is_perimeter=True,
                    is_hole=False,
                    extrusion_width=self.params.line_width,
                    feed_rate=self.params.print_speed
                )
                layer_contours.append(layer_contour)

                # Offset inward for next perimeter (simplified)
                offset_distance = self.params.line_width
                current_contour = self._offset_contour(current_contour, -offset_distance)

        return layer_contours

    def _generate_5axis_perimeters(self, contours: List[np.ndarray],
                                 surface_normals: np.ndarray) -> List[LayerContour]:
        """Generate 5-axis perimeter toolpaths with varying orientations"""
        layer_contours = []

        for contour_points in contours:
            if len(contour_points) < 3:
                continue

            # Calculate normals for each point along the contour
            point_normals = self._interpolate_normals_along_contour(
                contour_points, surface_normals)

            # Generate perimeters with 5-axis orientations
            current_contour = contour_points
            current_normals = point_normals

            for perimeter_idx in range(self.params.perimeter_count):
                if len(current_contour) < 3:
                    break

                # Check kinematic feasibility for each point
                feasible_points = []
                feasible_normals = []

                for point, normal in zip(current_contour, current_normals):
                    # Test if this position/orientation is reachable
                    joint_angles = self.kinematics.inverse_kinematics(point, normal)
                    if joint_angles is not None:
                        feasible_points.append(point)
                        feasible_normals.append(normal)

                if len(feasible_points) > 2:
                    layer_contour = LayerContour(
                        points=np.array(feasible_points),
                        normals=np.array(feasible_normals),
                        is_perimeter=True,
                        is_hole=False,
                        extrusion_width=self.params.line_width,
                        feed_rate=self.params.print_speed * 0.8  # Slower for 5-axis
                    )
                    layer_contours.append(layer_contour)

                # Offset for next perimeter
                current_contour = self._offset_contour(current_contour, -self.params.line_width)
                if len(current_contour) < 3:
                    break
                current_normals = self._interpolate_normals_along_contour(
                    current_contour, surface_normals)

        return layer_contours

    def _generate_infill(self, contours: List[np.ndarray], height: float,
                        surface_normal: np.ndarray) -> List[LayerContour]:
        """Generate infill patterns for traditional slicing"""
        if self.params.infill_density <= 0:
            return []

        infill_paths = []

        for contour_points in contours:
            if len(contour_points) < 3:
                continue

            # Create 2D polygon for infill generation
            # Project to 2D plane perpendicular to surface normal
            u_axis = np.array([1, 0, 0])
            if abs(np.dot(u_axis, surface_normal)) > 0.9:
                u_axis = np.array([0, 1, 0])

            u_axis = u_axis - np.dot(u_axis, surface_normal) * surface_normal
            u_axis = u_axis / np.linalg.norm(u_axis)
            v_axis = np.cross(surface_normal, u_axis)

            # Project contour to 2D
            points_2d = np.column_stack([
                np.dot(contour_points, u_axis),
                np.dot(contour_points, v_axis)
            ])

            # Generate infill pattern
            if self.params.infill_pattern == "lines":
                infill_2d = self._generate_line_infill(points_2d, height)
            elif self.params.infill_pattern == "grid":
                infill_2d = self._generate_grid_infill(points_2d, height)
            else:
                # Default to lines
                infill_2d = self._generate_line_infill(points_2d, height)

            # Convert back to 3D
            for path_2d in infill_2d:
                if len(path_2d) > 1:
                    path_3d = (path_2d[:, 0:1] * u_axis.reshape(1, -1) +
                              path_2d[:, 1:2] * v_axis.reshape(1, -1) +
                              height * surface_normal.reshape(1, -1))

                    normals = np.tile(surface_normal, (len(path_3d), 1))

                    infill_path = LayerContour(
                        points=path_3d,
                        normals=normals,
                        is_perimeter=False,
                        extrusion_width=self.params.line_width,
                        feed_rate=self.params.print_speed * 1.2  # Faster for infill
                    )
                    infill_paths.append(infill_path)

        return infill_paths

    def _generate_curved_infill(self, contours: List[np.ndarray],
                              surface_points: np.ndarray,
                              surface_normals: np.ndarray) -> List[LayerContour]:
        """Generate infill following curved surface"""
        if self.params.infill_density <= 0:
            return []

        infill_paths = []

        # Create infill pattern that follows the surface curvature
        for contour_points in contours:
            if len(contour_points) < 3:
                continue

            # Generate curved infill paths
            # This is simplified - real implementation would use advanced algorithms
            curved_paths = self._generate_gyroid_on_surface(
                contour_points, surface_points, surface_normals)

            for path_points, path_normals in curved_paths:
                if len(path_points) > 1:
                    infill_path = LayerContour(
                        points=path_points,
                        normals=path_normals,
                        is_perimeter=False,
                        extrusion_width=self.params.line_width,
                        feed_rate=self.params.print_speed
                    )
                    infill_paths.append(infill_path)

        return infill_paths

    def _analyze_mesh_geometry(self, mesh: trimesh.Trimesh) -> Dict:
        """Analyze mesh geometry to determine optimal slicing strategy"""
        # Calculate face normals and curvature
        face_normals = mesh.face_normals
        face_areas = mesh.area_faces

        # Find dominant orientations
        normal_histogram = self._compute_normal_histogram(face_normals, face_areas)

        # Identify high-curvature regions
        curvature_map = self._compute_vertex_curvature(mesh)

        return {
            'face_normals': face_normals,
            'normal_histogram': normal_histogram,
            'curvature_map': curvature_map,
            'dominant_normals': self._find_dominant_normals(normal_histogram)
        }

    def _generate_curved_surfaces(self, mesh: trimesh.Trimesh,
                                analysis: Dict) -> List[Dict]:
        """Generate curved slicing surfaces based on geometry analysis"""
        surfaces = []

        # Get mesh bounds
        bounds = mesh.bounds
        z_min, z_max = bounds[0][2], bounds[1][2]

        # For now, generate surfaces as offset from mesh surface
        # Real implementation would be much more sophisticated
        layer_count = int((z_max - z_min) / self.params.layer_height)

        # Limit layer count to prevent excessive computation
        if layer_count > 50:
            print(f"Limiting layer count from {layer_count} to 50 for performance")
            layer_count = 50

        for i in range(layer_count):
            # Create offset surface
            offset_distance = self.params.layer_height * i

            # Sample points on mesh surface and offset by normals
            sample_indices = np.random.choice(len(mesh.vertices),
                                            size=min(1000, len(mesh.vertices)//10),
                                            replace=False)

            surface_points = mesh.vertices[sample_indices]

            # Calculate normals at sampled points (simplified)
            vertex_normals = mesh.vertex_normals[sample_indices]

            # Offset points
            offset_points = surface_points + vertex_normals * offset_distance

            surface = {
                'points': offset_points,
                'normals': vertex_normals,
                'mean_height': z_min + offset_distance,
                'layer_index': i
            }
            surfaces.append(surface)

        return surfaces

    # Helper methods for geometric operations
    def _offset_contour(self, contour: np.ndarray, distance: float) -> np.ndarray:
        """Offset a contour by specified distance (simplified implementation)"""
        if len(contour) < 3:
            return contour

        # Simplified offset - just scale from centroid
        centroid = np.mean(contour, axis=0)
        vectors = contour - centroid
        lengths = np.linalg.norm(vectors, axis=1)

        # Avoid division by zero
        mask = lengths > 1e-6
        if not np.any(mask):
            return contour

        scale_factor = (lengths - distance) / lengths
        scale_factor = np.maximum(scale_factor, 0.1)  # Minimum scale

        offset_contour = centroid + vectors * scale_factor[:, np.newaxis]
        return offset_contour[mask]

    def _generate_line_infill(self, polygon_2d: np.ndarray, height: float) -> List[np.ndarray]:
        """Generate line infill pattern"""
        if len(polygon_2d) < 3:
            return []

        # Get bounding box
        min_coords = np.min(polygon_2d, axis=0)
        max_coords = np.max(polygon_2d, axis=0)

        # Generate parallel lines
        spacing = self.params.line_width / self.params.infill_density
        angle = math.radians(45)  # 45-degree lines

        lines = []
        y_start = min_coords[1]
        while y_start <= max_coords[1]:
            # Create line endpoints
            x_start = min_coords[0] - abs(max_coords[1] - min_coords[1])
            x_end = max_coords[0] + abs(max_coords[1] - min_coords[1])

            y_offset = (y_start - min_coords[1]) * math.tan(angle)

            line = np.array([
                [x_start + y_offset, y_start],
                [x_end + y_offset, y_start]
            ])
            lines.append(line)

            y_start += spacing

        return lines

    def _generate_grid_infill(self, polygon_2d: np.ndarray, height: float) -> List[np.ndarray]:
        """Generate grid infill pattern"""
        # Combine horizontal and vertical lines
        horizontal_lines = self._generate_line_infill(polygon_2d, height)

        # Rotate for vertical lines
        rotated_polygon = np.column_stack([polygon_2d[:, 1], -polygon_2d[:, 0]])
        vertical_lines_rotated = self._generate_line_infill(rotated_polygon, height)

        # Rotate back
        vertical_lines = []
        for line in vertical_lines_rotated:
            rotated_back = np.column_stack([-line[:, 1], line[:, 0]])
            vertical_lines.append(rotated_back)

        return horizontal_lines + vertical_lines

    def _interpolate_normals_along_contour(self, contour_points: np.ndarray,
                                         surface_normals: np.ndarray) -> np.ndarray:
        """Interpolate surface normals along contour points"""
        # Simplified: use nearest neighbor for now
        if len(surface_normals) == 0:
            return np.tile([0, 0, 1], (len(contour_points), 1))

        # For each contour point, find nearest surface point normal
        tree = cKDTree(surface_normals[:, :3])  # Assuming first 3 are positions
        _, indices = tree.query(contour_points)

        return surface_normals[indices]

    def _compute_normal_histogram(self, normals: np.ndarray,
                                weights: np.ndarray) -> Dict:
        """Compute histogram of surface normals weighted by area"""
        # Simplified implementation
        return {'normals': normals, 'weights': weights}

    def _compute_vertex_curvature(self, mesh: trimesh.Trimesh) -> np.ndarray:
        """Compute curvature at each vertex"""
        curvatures = np.zeros(len(mesh.vertices))

        for i in range(len(mesh.vertices)):
            curvatures[i] = self.adaptive_height.calculate_curvature(
                mesh.vertices, mesh.faces, i)

        return curvatures

    def _find_dominant_normals(self, histogram: Dict) -> np.ndarray:
        """Find dominant surface normal directions"""
        normals = histogram['normals']
        weights = histogram['weights']

        # Find most common normal directions
        # Simplified: return top few normals by weight
        sorted_indices = np.argsort(weights)[::-1]
        return normals[sorted_indices[:5]]  # Top 5 normals

    def _generate_curved_contours(self, mesh: trimesh.Trimesh,
                                surface_points: np.ndarray,
                                surface_normals: np.ndarray) -> List[np.ndarray]:
        """Generate contours following curved surface"""
        # Simplified implementation - would need advanced algorithms
        contours = []

        # Group points by proximity and create contours
        if len(surface_points) > 10:
            # Simple clustering approach
            tree = cKDTree(surface_points)

            # Create simplified contour from point cloud
            hull_indices = self._compute_2d_hull_on_surface(surface_points, surface_normals)
            if len(hull_indices) > 2:
                contours.append(surface_points[hull_indices])

        return contours

    def _compute_2d_hull_on_surface(self, points: np.ndarray,
                                   normals: np.ndarray) -> np.ndarray:
        """Compute convex hull projected onto surface"""
        if len(points) < 3:
            return np.array([], dtype=int)

        # Project to mean normal plane
        mean_normal = np.mean(normals, axis=0)
        mean_normal = mean_normal / np.linalg.norm(mean_normal)

        # Create 2D coordinate system
        u_axis = np.array([1, 0, 0])
        if abs(np.dot(u_axis, mean_normal)) > 0.9:
            u_axis = np.array([0, 1, 0])

        u_axis = u_axis - np.dot(u_axis, mean_normal) * mean_normal
        u_axis = u_axis / np.linalg.norm(u_axis)
        v_axis = np.cross(mean_normal, u_axis)

        # Project to 2D
        points_2d = np.column_stack([
            np.dot(points, u_axis),
            np.dot(points, v_axis)
        ])

        # Compute convex hull
        try:
            from scipy.spatial import ConvexHull
            hull = ConvexHull(points_2d)
            return hull.vertices
        except:
            # Fallback: return all points
            return np.arange(len(points))

    def _generate_gyroid_on_surface(self, contour_points: np.ndarray,
                                   surface_points: np.ndarray,
                                   surface_normals: np.ndarray) -> List[Tuple[np.ndarray, np.ndarray]]:
        """Generate gyroid infill pattern on curved surface"""
        # Simplified gyroid generation
        paths = []

        if len(surface_points) > 10:
            # Create sinusoidal paths following surface
            num_paths = max(2, int(self.params.infill_density * 10))

            for i in range(num_paths):
                # Create path points
                t = np.linspace(0, 2*np.pi, 20)
                offset = i * 0.5

                # Sample points from surface
                indices = np.linspace(0, len(surface_points)-1, len(t), dtype=int)
                path_points = surface_points[indices]
                path_normals = surface_normals[indices]

                paths.append((path_points, path_normals))

        return paths

    def _generate_adaptive_heights(self, mesh: trimesh.Trimesh,
                                 z_min: float, z_max: float) -> np.ndarray:
        """Generate adaptive layer heights based on mesh geometry"""
        heights = []
        current_z = z_min + self.params.layer_height / 2

        while current_z < z_max:
            # Find nearby vertices to determine local curvature
            nearby_vertices = mesh.vertices[
                np.abs(mesh.vertices[:, 2] - current_z) < self.params.layer_height
            ]

            if len(nearby_vertices) > 0:
                # Calculate average curvature in this region
                avg_curvature = 0.0
                for vertex in nearby_vertices[:10]:  # Sample max 10 points
                    vertex_idx = np.argmin(np.sum((mesh.vertices - vertex)**2, axis=1))
                    curvature = self.adaptive_height.calculate_curvature(
                        mesh.vertices, mesh.faces, vertex_idx)
                    avg_curvature += curvature

                avg_curvature /= min(len(nearby_vertices), 10)

                # Get adaptive height
                adaptive_height = self.adaptive_height.get_layer_height(avg_curvature)
            else:
                adaptive_height = self.params.layer_height

            heights.append(current_z)
            current_z += adaptive_height

        return np.array(heights)


# Example usage and testing
if __name__ == "__main__":
    # Test the slicing engine
    from five_axis_kinematics import create_machine_configs

    # Create machine and slicer
    machine_config = create_machine_configs()["trunnion_table"]
    kinematics = FiveAxisKinematics(machine_config)

    # Set slicing parameters
    params = SliceParameters(
        layer_height=0.2,
        line_width=0.4,
        infill_density=0.2,
        adaptive_layers=True,
        curved_layers=True
    )

    slicer = FiveAxisSlicingEngine(kinematics, params)

    # Create a simple test mesh (cube)
    try:
        test_mesh = trimesh.creation.box(extents=[20, 20, 20])
        print("Created test cube")

        # Test different slicing modes
        print("\n=== Testing 3-axis slicing ===")
        layers_3axis = slicer.slice_mesh(test_mesh, "3axis")
        print(f"Generated {len(layers_3axis)} layers")

        print("\n=== Testing 3+2 slicing ===")
        layers_3plus2 = slicer.slice_mesh(test_mesh, "3plus2")
        print(f"Generated {len(layers_3plus2)} layers")

        print("\n=== Testing 5-axis slicing ===")
        layers_5axis = slicer.slice_mesh(test_mesh, "5axis")
        print(f"Generated {len(layers_5axis)} layers")

        # Print layer information
        if layers_3axis:
            layer = layers_3axis[0]
            print(f"Sample layer: {len(layer.contours)} contours, {len(layer.infill_paths)} infill paths")

    except Exception as e:
        print(f"Test failed: {e}")
        import traceback
        traceback.print_exc()