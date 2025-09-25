#!/usr/bin/env python3
"""
Advanced Slicing Features Integration
Implements Fractal Cortex enhancement features including:
- Sub-volume segmenting (manual/auto overhang detection)
- Non-planar slicing (conic and tilted modes)
- NURBS-based slicing for free-form surfaces
- PAX kinematics for complex geometries
- Performance optimizations
"""

import numpy as np
import trimesh
import json
import math
import random
from typing import List, Dict, Tuple, Optional, Any
from dataclasses import dataclass
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor
import multiprocessing as mp
from trimesh.transformations import rotation_matrix

# Import our existing modules
try:
    from five_axis_kinematics import FiveAxisKinematics
    from five_axis_slicer_engine import SliceParameters, Layer, Toolpath
    from high_performance_slicer_no_numba import HighPerformanceSlicingEngine
except ImportError:
    print("Warning: Core modules not available. Using fallback definitions.")

    # Fallback definitions
    @dataclass
    class Toolpath:
        points: List[List[float]]
        feed_rate: float = 50.0

    @dataclass
    class Layer:
        z_height: float
        contours: List[Toolpath]
        infill_paths: List[Toolpath]

    class SliceParameters:
        def __init__(self):
            self.layer_height = 0.2
            self.curved_layers = False
            self.adaptive_layers = False

    class FiveAxisKinematics:
        pass

    class HighPerformanceSlicingEngine:
        def slice_mesh_parallel(self, mesh, mode, params, kinematics):
            # Simple fallback slicing
            return [Layer(z_height=0.0, contours=[], infill_paths=[])]


@dataclass
class SlicingSegment:
    """Represents a sub-volume segment with specific slicing method"""
    mesh: trimesh.Trimesh
    method: str  # 'z-planar', 'conic', 'tilted', 'nurbs'
    parameters: Dict[str, Any]
    segment_id: int
    bounds: np.ndarray


@dataclass
class ConicParameters:
    """Parameters for conic slicing"""
    center_x: float = 0.0
    center_y: float = 0.0
    mode: str = 'outside'  # 'inside' or 'outside'
    subdivision_level: int = 5


@dataclass
class TiltedParameters:
    """Parameters for tilted slicing"""
    tilt_axis: str = 'x'  # 'x' or 'y'
    angle: float = 45.0  # degrees


@dataclass
class PAXKinematicsConfig:
    """PAX kinematics configuration"""
    zrot_offset: float = 30.0
    tilt_offset: float = 50.0
    use_pax: bool = False


class SubVolumeSegmenter:
    """Advanced sub-volume segmenting with automatic overhang detection"""

    def __init__(self):
        self.overhang_threshold = 45.0  # degrees

    def segment_model_manual(self, mesh: trimesh.Trimesh, planes: List[Dict]) -> List[SlicingSegment]:
        """Manual segmentation using user-defined planes"""
        print(f"Segmenting model manually with {len(planes)} planes...")

        segments = []
        current_mesh = mesh.copy()

        for i, plane in enumerate(planes):
            try:
                # Create a section at the plane
                section = current_mesh.section(
                    plane_origin=plane['pos'],
                    plane_normal=plane['normal']
                )

                if section and hasattr(section, 'vertices') and len(section.vertices) > 0:
                    # Convert 2D section to 3D mesh if needed
                    if hasattr(section, 'to_3D'):
                        segment_mesh = section.to_3D()
                    else:
                        # Create a simple extrusion for demonstration
                        segment_mesh = self._create_segment_mesh(section, plane)

                    if segment_mesh and len(segment_mesh.vertices) > 0:
                        segment = SlicingSegment(
                            mesh=segment_mesh,
                            method=plane.get('method', 'z-planar'),
                            parameters=plane.get('parameters', {}),
                            segment_id=i,
                            bounds=segment_mesh.bounds
                        )
                        segments.append(segment)
                        print(f"  Segment {i}: {len(segment_mesh.vertices)} vertices")

            except Exception as e:
                print(f"Warning: Could not create segment {i}: {e}")
                continue

        return segments

    def _create_segment_mesh(self, section, plane: Dict) -> trimesh.Trimesh:
        """Create a 3D mesh from a 2D section"""
        try:
            # Simple approach: extrude the section
            if hasattr(section, 'vertices') and len(section.vertices) > 0:
                vertices_2d = section.vertices

                # Add Z coordinate based on plane position
                z_coord = plane['pos'][2]
                vertices_3d = np.column_stack([vertices_2d, np.full(len(vertices_2d), z_coord)])

                # Create triangulated faces if not present
                if not hasattr(section, 'faces') or len(section.faces) == 0:
                    from scipy.spatial import Delaunay
                    tri = Delaunay(vertices_2d)
                    faces = tri.simplices
                else:
                    faces = section.faces

                return trimesh.Trimesh(vertices=vertices_3d, faces=faces)

        except Exception as e:
            print(f"Warning: Could not create segment mesh: {e}")
            return None

    def auto_detect_overhangs(self, mesh: trimesh.Trimesh) -> List[Dict]:
        """Automatically detect overhangs and suggest segmentation planes"""
        print(f"Auto-detecting overhangs (threshold: {self.overhang_threshold}°)...")

        # Calculate face normals and angles to Z-axis
        normals = mesh.face_normals
        angles = np.degrees(np.arccos(np.clip(np.abs(normals[:, 2]), 0, 1)))

        # Find overhang faces
        overhang_faces = np.where(angles > self.overhang_threshold)[0]

        if len(overhang_faces) == 0:
            print("No overhangs detected")
            return []

        print(f"Found {len(overhang_faces)} overhang faces")

        # Get centroids of overhang faces
        centroids = mesh.triangles_center[overhang_faces]

        # Simple clustering: find natural break points in Z-direction
        z_coords = centroids[:, 2]
        z_sorted = np.sort(np.unique(z_coords))

        # Create planes at major Z-breaks
        planes = []
        if len(z_sorted) > 1:
            # Find largest gaps
            gaps = np.diff(z_sorted)
            major_gaps = np.where(gaps > np.mean(gaps) * 1.5)[0]

            for gap_idx in major_gaps:
                z_plane = z_sorted[gap_idx] + gaps[gap_idx] / 2
                plane = {
                    'pos': [0, 0, z_plane],
                    'normal': [0, 0, 1],
                    'method': 'conic',  # Suggest conic for overhangs
                    'parameters': {'mode': 'outside', 'angle': 30}
                }
                planes.append(plane)
                print(f"  Suggested plane at Z={z_plane:.2f}")

        return planes

    def save_segments_config(self, segments: List[SlicingSegment], filename: str = 'segments.json'):
        """Save segmentation configuration"""
        config = {
            'segments': [],
            'timestamp': str(np.datetime64('now')),
            'total_segments': len(segments)
        }

        for segment in segments:
            seg_data = {
                'id': segment.segment_id,
                'method': segment.method,
                'parameters': segment.parameters,
                'bounds': segment.bounds.tolist(),
                'vertex_count': len(segment.mesh.vertices),
                'face_count': len(segment.mesh.faces)
            }
            config['segments'].append(seg_data)

        with open(filename, 'w') as f:
            json.dump(config, f, indent=2)

        print(f"Saved segmentation config to {filename}")

    def load_segments_config(self, filename: str = 'segments.json') -> Dict:
        """Load segmentation configuration"""
        try:
            with open(filename, 'r') as f:
                config = json.load(f)
            print(f"Loaded segmentation config: {config['total_segments']} segments")
            return config
        except FileNotFoundError:
            print(f"Segments config file {filename} not found")
            return {}


class NonPlanarSlicer:
    """Advanced non-planar slicing with conic and tilted modes"""

    def __init__(self):
        pass

    def conic_space_mapping(self, cx: float, cy: float, x: float, y: float, z: float,
                           direction: str = 'direct') -> Tuple[float, float, float, float]:
        """Conic space mapping from xyzdims.com approach"""
        dx = x - cx
        dy = y - cy
        d = math.sqrt(dx**2 + dy**2)
        rot = math.atan2(dy, dx) if d > 1e-10 else 0.0

        if direction == 'direct':
            z1 = z - d
        else:  # inverse
            z1 = z + d

        return x, y, z1, rot

    def conic_slice(self, mesh: trimesh.Trimesh, params: ConicParameters) -> List[Toolpath]:
        """Perform conic slicing"""
        print(f"Performing conic slicing (mode: {params.mode}, center: {params.center_x}, {params.center_y})")

        try:
            # Ensure mesh is valid
            mesh.process()

            # Apply subdivision if requested
            if params.subdivision_level > 0:
                print(f"Subdividing mesh (level: {params.subdivision_level})")
                mesh = mesh.subdivide_loop(iterations=min(params.subdivision_level, 2))

            # Transform vertices to conic space
            vertices = mesh.vertices.copy()
            rotations = np.zeros(len(vertices))

            for i, v in enumerate(vertices):
                x, y, z, rot = self.conic_space_mapping(
                    params.center_x, params.center_y, v[0], v[1], v[2], 'inverse'
                )
                vertices[i] = [x, y, z]
                rotations[i] = rot

            # Create deformed mesh
            deformed_mesh = trimesh.Trimesh(vertices, mesh.faces)

            # Perform planar slicing on deformed mesh
            layers = self._slice_mesh_planar(deformed_mesh)

            # Transform back to original space with rotations
            toolpaths = []
            for layer_idx, layer in enumerate(layers):
                layer_toolpaths = []

                for contour in layer.get('contours', []):
                    points = []

                    for point in contour:
                        if len(point) >= 3:
                            # Transform back to conic space
                            x, y, z, rot = self.conic_space_mapping(
                                params.center_x, params.center_y,
                                point[0], point[1], point[2], 'direct'
                            )

                            # Apply mode rotation
                            if params.mode == 'inside':
                                rot += math.pi

                            # Create toolpath point with rotation
                            points.append([x, y, z, rot])

                    if len(points) > 0:
                        toolpath = Toolpath(
                            points=points,
                            feed_rate=50.0
                        )
                        toolpaths.append(toolpath)

            print(f"Generated {len(toolpaths)} conic toolpaths")
            return toolpaths

        except Exception as e:
            print(f"Error in conic slicing: {e}")
            return []

    def tilted_slice(self, mesh: trimesh.Trimesh, params: TiltedParameters) -> List[Toolpath]:
        """Perform tilted slicing"""
        print(f"Performing tilted slicing (axis: {params.tilt_axis}, angle: {params.angle}°)")

        try:
            # Create rotation matrix
            theta = math.radians(params.angle)
            if params.tilt_axis == 'x':
                rot_axis = [1, 0, 0]
            elif params.tilt_axis == 'y':
                rot_axis = [0, 1, 0]
            else:
                rot_axis = [0, 0, 1]

            rot_mat = rotation_matrix(theta, rot_axis)

            # Transform mesh
            transformed_mesh = mesh.copy()
            transformed_mesh.apply_transform(rot_mat)

            # Slice in transformed space
            layers = self._slice_mesh_planar(transformed_mesh)

            # Transform toolpaths back
            inv_rot_mat = rotation_matrix(-theta, rot_axis)
            toolpaths = []

            for layer in layers:
                for contour in layer.get('contours', []):
                    points = []

                    for point in contour:
                        if len(point) >= 3:
                            # Transform back to original space
                            point_4d = np.append(point[:3], 1)  # Homogeneous coordinates
                            transformed_point = np.dot(inv_rot_mat, point_4d)[:3]
                            points.append(transformed_point.tolist())

                    if len(points) > 0:
                        toolpath = Toolpath(
                            points=points,
                            feed_rate=50.0
                        )
                        toolpaths.append(toolpath)

            print(f"Generated {len(toolpaths)} tilted toolpaths")
            return toolpaths

        except Exception as e:
            print(f"Error in tilted slicing: {e}")
            return []

    def _slice_mesh_planar(self, mesh: trimesh.Trimesh) -> List[Dict]:
        """Simple planar slicing for internal use"""
        # Simplified planar slicing - in real implementation, use your existing slicer
        try:
            bounds = mesh.bounds
            z_min, z_max = bounds[0][2], bounds[1][2]
            layer_height = 0.2

            layers = []
            z_current = z_min

            while z_current < z_max:
                # Create intersection at current Z
                try:
                    section = mesh.section(plane_origin=[0, 0, z_current],
                                         plane_normal=[0, 0, 1])

                    if section and hasattr(section, 'entities'):
                        contours = []
                        for entity in section.entities:
                            if hasattr(entity, 'points'):
                                # Convert 2D points to 3D
                                points_3d = [[p[0], p[1], z_current] for p in entity.points]
                                contours.append(points_3d)

                        if contours:
                            layers.append({'z': z_current, 'contours': contours})

                except Exception as e:
                    pass  # Skip failed intersections

                z_current += layer_height

            return layers

        except Exception as e:
            print(f"Error in planar slicing: {e}")
            return []


class PAXKinematics:
    """PAX kinematics for complex 5-axis movements"""

    def __init__(self, config: PAXKinematicsConfig):
        self.config = config

    def pax_inverse_kinematics(self, x: float, y: float, z: float,
                              a: float, b: float) -> Tuple[float, float, float]:
        """Compute PAX inverse kinematics to keep nozzle tip fixed"""
        if not self.config.use_pax:
            return x, y, z

        # Convert angles to radians
        a_rad = math.radians(a)
        b_rad = math.radians(b)

        # Rotation matrices
        rot_a = np.array([
            [np.cos(a_rad), -np.sin(a_rad), 0],
            [np.sin(a_rad), np.cos(a_rad), 0],
            [0, 0, 1]
        ])

        rot_b = np.array([
            [np.cos(b_rad), 0, np.sin(b_rad)],
            [0, 1, 0],
            [-np.sin(b_rad), 0, np.cos(b_rad)]
        ])

        # Apply transformations
        pos = np.array([x, y, z])
        transformed_pos = np.dot(rot_b, np.dot(rot_a, pos))

        # Apply offsets
        z_offset = self.config.zrot_offset + self.config.tilt_offset * np.sin(b_rad)
        adjusted_pos = transformed_pos + np.array([0, 0, z_offset])

        return adjusted_pos[0], adjusted_pos[1], adjusted_pos[2]

    def apply_pax_to_toolpath(self, toolpath: Toolpath) -> Toolpath:
        """Apply PAX kinematics to a toolpath"""
        if not self.config.use_pax:
            return toolpath

        adjusted_points = []

        for point in toolpath.points:
            if len(point) >= 5:  # [x, y, z, e, a, b]
                x, y, z = point[:3]
                a, b = point[4:6] if len(point) >= 6 else (0, 0)

                # Apply PAX transformation
                x_adj, y_adj, z_adj = self.pax_inverse_kinematics(x, y, z, a, b)

                adjusted_point = [x_adj, y_adj, z_adj] + point[3:]
                adjusted_points.append(adjusted_point)
            else:
                adjusted_points.append(point)

        return Toolpath(
            points=adjusted_points,
            feed_rate=toolpath.feed_rate if hasattr(toolpath, 'feed_rate') else 50.0
        )


class FuzzySkinEffect:
    def __init__(self, config):
        self.config = config

    def _calculate_distance(self, p1, p2):
        return np.linalg.norm(np.array(p1) - np.array(p2))

    def _interpolate_fuzzy(self, start_point, end_point):
        new_points = []
        distance = self._calculate_distance(start_point, end_point)
        if distance < 1e-6:
            return [start_point]

        num_segments = max(1, int(distance / self.config.fuzzy_skin_resolution))
        
        for i in range(num_segments + 1):
            t = i / num_segments
            x_new = start_point[0] + (end_point[0] - start_point[0]) * t
            y_new = start_point[1] + (end_point[1] - start_point[1]) * t
            z_new = start_point[2] + (end_point[2] - start_point[2]) * t

            z_displacement = 0
            if not ((i == 0 or i == num_segments) and self.config.fuzzy_skin_connect_walls):
                 z_displacement = random.uniform(self.config.fuzzy_skin_z_min, self.config.fuzzy_skin_z_max)
            
            z_new += z_displacement
            
            new_points.append([x_new, y_new, z_new])

        return new_points

    def apply(self, toolpaths: List[Toolpath]) -> List[Toolpath]:
        fuzzy_toolpaths = []
        for toolpath in toolpaths:
            if not toolpath.points or len(toolpath.points) < 2:
                fuzzy_toolpaths.append(toolpath)
                continue

            new_points = []
            # The first point of the first segment is the start of the toolpath
            if toolpath.points:
                new_points.extend(self._interpolate_fuzzy(toolpath.points[0], toolpath.points[1]))

            for i in range(1, len(toolpath.points) - 1):
                start_point = toolpath.points[i]
                end_point = toolpath.points[i+1]
                interpolated_points = self._interpolate_fuzzy(start_point, end_point)
                
                # Avoid duplicating points
                if new_points and interpolated_points and self._calculate_distance(new_points[-1], interpolated_points[0]) < 1e-5:
                    interpolated_points.pop(0)
                
                new_points.extend(interpolated_points)
            
            if new_points:
                fuzzy_toolpaths.append(Toolpath(points=new_points, feed_rate=toolpath.feed_rate))
            else:
                fuzzy_toolpaths.append(toolpath) # Append original if something went wrong

        return fuzzy_toolpaths


class AdvancedSlicingEngine:
    """Main engine integrating all advanced slicing features"""

    def __init__(self):
        self.segmenter = SubVolumeSegmenter()
        self.nonplanar_slicer = NonPlanarSlicer()
        self.pax_kinematics = PAXKinematics(PAXKinematicsConfig())
        self.high_perf_engine = None
        self.fuzzy_effect = None

        # Try to initialize high-performance engine
        try:
            self.high_perf_engine = HighPerformanceSlicingEngine()
        except:
            pass

    def slice_with_advanced_features(self, mesh: trimesh.Trimesh,
                                   use_segmentation: bool = True,
                                   use_overhang_detection: bool = True,
                                   segment_methods: Dict[int, str] = None,
                                   config=None) -> List[Toolpath]:
        """Perform advanced slicing with all features"""

        print("Starting advanced slicing with enhanced features...")
        print(f"Mesh: {len(mesh.vertices)} vertices, {len(mesh.faces)} faces")

        all_layers = []

        if use_segmentation:
            # Step 1: Segment the model
            print("\n=== STEP 1: Model Segmentation ===")

            segments = []
            if use_overhang_detection:
                # Auto-detect overhangs and create segments
                overhang_planes = self.segmenter.auto_detect_overhangs(mesh)

                if overhang_planes:
                    segments = self.segmenter.segment_model_manual(mesh, overhang_planes)
                else:
                    # No overhangs, use whole mesh
                    segments = [SlicingSegment(
                        mesh=mesh,
                        method='z-planar',
                        parameters={},
                        segment_id=0,
                        bounds=mesh.bounds
                    )]
            else:
                # Manual segmentation (would need user-defined planes)
                segments = [SlicingSegment(
                    mesh=mesh,
                    method='z-planar',
                    parameters={},
                    segment_id=0,
                    bounds=mesh.bounds
                )]

            # Step 2: Apply methods to segments
            print(f"\n=== STEP 2: Processing {len(segments)} Segments ===")

            for segment in segments:
                print(f"\nProcessing segment {segment.segment_id} with method: {segment.method}")

                # Override method if specified
                if segment_methods and segment.segment_id in segment_methods:
                    segment.method = segment_methods[segment.segment_id]
                    print(f"  Method overridden to: {segment.method}")

                # Apply appropriate slicing method
                segment_layers = self._slice_segment_to_layers(segment)
                all_layers.extend(segment_layers)

            # Save segmentation config
            self.segmenter.save_segments_config(segments, 'last_segmentation.json')

        else:
            # Direct slicing without segmentation
            print("\n=== Direct Slicing (No Segmentation) ===")
            segment = SlicingSegment(
                mesh=mesh,
                method='z-planar',
                parameters={},
                segment_id=0,
                bounds=mesh.bounds
            )
            all_layers = self._slice_segment_to_layers(segment)

        # Step 3: Post-processing effects
        if config and config.fuzzy_skin and config.fuzzy_skin_top_surface:
            print("\n=== STEP 3: Applying Post-Processing Effects ===")
            self.fuzzy_effect = FuzzySkinEffect(config)
            
            if all_layers:
                # Identify top layer
                top_layer_index = -1
                max_z = -float('inf')
                for i, layer in enumerate(all_layers):
                    if layer.z_height > max_z:
                        max_z = layer.z_height
                        top_layer_index = i

                if top_layer_index != -1:
                    print(f"  Applying Fuzzy Skin to top layer at Z={all_layers[top_layer_index].z_height}")
                    top_layer = all_layers[top_layer_index]
                    top_layer.contours = self.fuzzy_effect.apply(top_layer.contours)

        # Flatten layers to toolpaths for output
        all_toolpaths = []
        for layer in all_layers:
            all_toolpaths.extend(layer.contours)
            all_toolpaths.extend(layer.infill_paths)

            # Apply PAX kinematics if enabled
            if self.pax_kinematics.config.use_pax:
                print("  Applying PAX kinematics...")
                all_toolpaths = [
                    self.pax_kinematics.apply_pax_to_toolpath(tp)
                    for tp in all_toolpaths
                ]

        print(f"\n=== SLICING COMPLETE ===")
        print(f"Total toolpaths generated: {len(all_toolpaths)}")

        return all_toolpaths

    def _slice_segment(self, segment: SlicingSegment) -> List[Toolpath]:
        """Slice a single segment using its specified method"""

        if segment.method == 'z-planar':
            # Use high-performance engine if available
            if self.high_perf_engine:
                # Create simple parameters
                class SimpleParams:
                    def __init__(self):
                        self.layer_height = 0.2
                        self.curved_layers = False
                        self.adaptive_layers = False

                params = SimpleParams()
                layers = self.high_perf_engine.slice_mesh_parallel(
                    segment.mesh, "3axis", params, None
                )

                # Convert layers to toolpaths
                toolpaths = []
                for layer in layers:
                    for contour in getattr(layer, 'contours', []):
                        if hasattr(contour, 'points'):
                            toolpaths.append(contour)

                return toolpaths
            else:
                return self._basic_planar_slice(segment.mesh)

        elif segment.method == 'conic':
            params = ConicParameters(**segment.parameters)
            return self.nonplanar_slicer.conic_slice(segment.mesh, params)

        elif segment.method == 'tilted':
            params = TiltedParameters(**segment.parameters)
            return self.nonplanar_slicer.tilted_slice(segment.mesh, params)

        else:
            print(f"Warning: Unknown slicing method '{segment.method}', using planar")
            return self._basic_planar_slice(segment.mesh)

    def _slice_segment_to_layers(self, segment: SlicingSegment) -> List[Layer]:
        """Helper to slice a segment and return layers"""
        if segment.method == 'z-planar':
            if self.high_perf_engine:
                class SimpleParams:
                    def __init__(self):
                        self.layer_height = 0.2
                        self.curved_layers = False
                        self.adaptive_layers = False
                params = SimpleParams()
                return self.high_perf_engine.slice_mesh_parallel(segment.mesh, "3axis", params, None)
            else:
                # Basic planar slice to layers
                layers = self._basic_planar_slice(segment.mesh)
                return [Layer(z_height=l['z'], contours=[Toolpath(points=c) for c in l['contours']], infill_paths=[]) for l in layers]
        
        # Non-planar methods return toolpaths directly, so we wrap them in a single layer for now
        # This part needs to be harmonized to work with layers consistently
        toolpaths = []
        if segment.method == 'conic':
            params = ConicParameters(**segment.parameters)
            toolpaths = self.nonplanar_slicer.conic_slice(segment.mesh, params)
        elif segment.method == 'tilted':
            params = TiltedParameters(**segment.parameters)
            toolpaths = self.nonplanar_slicer.tilted_slice(segment.mesh, params)
        else:
            print(f"Warning: Unknown slicing method '{segment.method}', using planar")
            layers = self._basic_planar_slice(segment.mesh)
            return [Layer(z_height=l['z'], contours=[Toolpath(points=c) for c in l['contours']], infill_paths=[]) for l in layers]

        if toolpaths:
            # Find average Z to represent layer height
            avg_z = np.mean([p[2] for tp in toolpaths for p in tp.points])
            return [Layer(z_height=avg_z, contours=toolpaths, infill_paths=[])]
        return []

    def _basic_planar_slice(self, mesh: trimesh.Trimesh) -> List[Toolpath]:
        """Basic planar slicing fallback"""
        try:
            bounds = mesh.bounds
            z_min, z_max = bounds[0][2], bounds[1][2]
            layer_height = 0.2

            toolpaths = []
            z_current = z_min

            while z_current < z_max:
                try:
                    section = mesh.section(plane_origin=[0, 0, z_current],
                                         plane_normal=[0, 0, 1])

                    if section and hasattr(section, 'entities'):
                        for entity in section.entities:
                            if hasattr(entity, 'points') and len(entity.points) > 1:
                                points_3d = [[p[0], p[1], z_current] for p in entity.points]
                                toolpath = Toolpath(
                                    points=points_3d,
                                    feed_rate=50.0
                                )
                                toolpaths.append(toolpath)

                except Exception:
                    pass

                z_current += layer_height

            return toolpaths

        except Exception as e:
            print(f"Error in basic planar slicing: {e}")
            return []


def test_advanced_features():
    """Test all advanced slicing features"""
    print("Testing Advanced Slicing Features")
    print("=" * 50)

    # Create test mesh
    cube = trimesh.creation.box(extents=[20, 20, 20])
    print(f"Created test cube: {len(cube.vertices)} vertices")

    # Initialize advanced engine
    engine = AdvancedSlicingEngine()

    # Test 1: Basic segmentation with overhang detection
    print("\nTest 1: Segmentation with overhang detection")
    toolpaths = engine.slice_with_advanced_features(
        cube,
        use_segmentation=True,
        use_overhang_detection=True
    )
    print(f"Result: {len(toolpaths)} toolpaths")

    # Test 2: Manual method assignment
    print("\nTest 2: Manual method assignment")
    segment_methods = {0: 'conic', 1: 'tilted'}
    toolpaths = engine.slice_with_advanced_features(
        cube,
        use_segmentation=True,
        segment_methods=segment_methods
    )
    print(f"Result: {len(toolpaths)} toolpaths")

    # Test 3: Non-planar slicing directly
    print("\nTest 3: Direct conic slicing")
    conic_params = ConicParameters(center_x=0, center_y=0, mode='outside')
    conic_toolpaths = engine.nonplanar_slicer.conic_slice(cube, conic_params)
    print(f"Result: {len(conic_toolpaths)} conic toolpaths")

    # Test 4: Tilted slicing
    print("\nTest 4: Tilted slicing")
    tilted_params = TiltedParameters(tilt_axis='x', angle=30)
    tilted_toolpaths = engine.nonplanar_slicer.tilted_slice(cube, tilted_params)
    print(f"Result: {len(tilted_toolpaths)} tilted toolpaths")

    print("\n" + "=" * 50)
    print("Advanced features test completed!")

    return {
        'segmentation': len(toolpaths),
        'conic': len(conic_toolpaths),
        'tilted': len(tilted_toolpaths)
    }


if __name__ == "__main__":
    test_advanced_features()