#!/usr/bin/env python3
"""
Fractal Cortex Integration for 5-Axis Multidirectional Slicing
Implements multidirectional chunking and collision avoidance concepts
"""

import numpy as np
import trimesh
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass
from concurrent.futures import ThreadPoolExecutor
import time

# Import our existing modules
try:
    from five_axis_kinematics import FiveAxisKinematics, create_machine_configs
    from five_axis_slicer_engine import SliceParameters, Layer, Toolpath
    from high_performance_slicer_no_numba import HighPerformanceSlicingEngine
except ImportError:
    print("Warning: Some modules not available. Using fallback definitions.")


@dataclass
class SlicingDirection:
    """Represents a slicing direction with position and orientation"""
    normal: np.ndarray  # Direction normal vector
    position: np.ndarray  # Plane position
    priority: int = 0  # Slicing order priority
    color: str = "blue"  # UI color (red for collision warnings)
    safe: bool = True  # Collision safety flag


@dataclass
class VolumeChunk:
    """Represents a sub-volume chunk for multidirectional slicing"""
    mesh: trimesh.Trimesh
    direction: SlicingDirection
    bounds: np.ndarray
    chunk_id: int
    layers: List = None


class CollisionDetector:
    """Detects potential collisions between nozzle and build plate/parts"""

    def __init__(self, kinematics: FiveAxisKinematics):
        self.kinematics = kinematics
        self.safety_margin = 5.0  # mm safety margin

    def check_direction_safety(self, direction: SlicingDirection,
                              mesh: trimesh.Trimesh) -> bool:
        """Check if slicing direction is collision-safe"""
        # Calculate required tool orientation
        tool_normal = -direction.normal  # Tool points opposite to slice normal

        # Check various points along the slicing path
        test_points = self._generate_test_points(mesh, direction)

        for point in test_points:
            # Calculate inverse kinematics for this position/orientation
            joint_angles = self.kinematics.inverse_kinematics(point, tool_normal)

            if joint_angles is None:
                return False  # Unreachable configuration

            # Check for collisions at this configuration
            if self._check_collision_at_config(point, joint_angles, mesh):
                return False

        return True

    def _generate_test_points(self, mesh: trimesh.Trimesh,
                            direction: SlicingDirection) -> List[np.ndarray]:
        """Generate test points along the slicing direction"""
        bounds = mesh.bounds

        # Create test points at regular intervals
        test_points = []
        for i in range(5):  # Test 5 points along the direction
            t = i / 4.0  # 0 to 1
            point = bounds[0] + t * (bounds[1] - bounds[0])
            test_points.append(point)

        return test_points

    def _check_collision_at_config(self, position: np.ndarray,
                                 joint_angles: np.ndarray,
                                 mesh: trimesh.Trimesh) -> bool:
        """Check for collision at specific joint configuration"""
        # Simplified collision detection - can be enhanced
        # Check if nozzle position is too close to build plate
        if position[2] < self.safety_margin:
            return True  # Too close to build plate

        return False  # No collision detected


class MultidirectionalSlicer:
    """Implements Fractal Cortex multidirectional slicing approach"""

    def __init__(self, kinematics: FiveAxisKinematics):
        self.kinematics = kinematics
        self.collision_detector = CollisionDetector(kinematics)
        self.high_perf_engine = HighPerformanceSlicingEngine(max_workers=4)
        self.slicing_directions = []

    def add_slicing_direction(self, normal: np.ndarray, position: np.ndarray) -> int:
        """Add a new slicing direction"""
        direction = SlicingDirection(
            normal=normal / np.linalg.norm(normal),  # Normalize
            position=position,
            priority=len(self.slicing_directions)
        )

        self.slicing_directions.append(direction)
        return len(self.slicing_directions) - 1

    def validate_directions(self, mesh: trimesh.Trimesh):
        """Validate all slicing directions for collision safety"""
        for direction in self.slicing_directions:
            direction.safe = self.collision_detector.check_direction_safety(direction, mesh)
            direction.color = "blue" if direction.safe else "red"

    def optimize_slicing_order(self):
        """Automatically order slicing directions to avoid collisions"""
        # Simple priority assignment - can be enhanced with more sophisticated algorithms
        safe_directions = [d for d in self.slicing_directions if d.safe]
        unsafe_directions = [d for d in self.slicing_directions if not d.safe]

        # Prioritize safe directions first
        for i, direction in enumerate(safe_directions):
            direction.priority = i

        # Mark unsafe directions with high priority (to be fixed)
        for i, direction in enumerate(unsafe_directions):
            direction.priority = len(safe_directions) + i

        # Sort by priority
        self.slicing_directions.sort(key=lambda d: d.priority)

    def create_volume_chunks(self, mesh: trimesh.Trimesh) -> List[VolumeChunk]:
        """Divide mesh into sub-volumes for multidirectional slicing"""
        chunks = []

        if len(self.slicing_directions) == 0:
            # Default single direction (normal to build plate)
            self.add_slicing_direction(np.array([0, 0, 1]), np.array([0, 0, 0]))

        # Simple chunking strategy - divide mesh into regions
        bounds = mesh.bounds
        total_volume = np.prod(bounds[1] - bounds[0])
        chunk_volume = total_volume / len(self.slicing_directions)

        for i, direction in enumerate(self.slicing_directions):
            if not direction.safe:
                continue  # Skip unsafe directions

            # Create chunk bounds (simplified)
            chunk_bounds = self._calculate_chunk_bounds(mesh, direction, i)

            # Extract mesh portion for this chunk
            chunk_mesh = self._extract_chunk_mesh(mesh, chunk_bounds)

            if chunk_mesh and len(chunk_mesh.vertices) > 0:
                chunk = VolumeChunk(
                    mesh=chunk_mesh,
                    direction=direction,
                    bounds=chunk_bounds,
                    chunk_id=i
                )
                chunks.append(chunk)

        return chunks

    def _calculate_chunk_bounds(self, mesh: trimesh.Trimesh,
                               direction: SlicingDirection, chunk_id: int) -> np.ndarray:
        """Calculate bounds for a specific chunk"""
        mesh_bounds = mesh.bounds

        # Simple division strategy - can be enhanced
        chunk_size = (mesh_bounds[1] - mesh_bounds[0]) / len(self.slicing_directions)

        min_bound = mesh_bounds[0] + chunk_id * chunk_size
        max_bound = min_bound + chunk_size

        return np.array([min_bound, max_bound])

    def _extract_chunk_mesh(self, mesh: trimesh.Trimesh,
                           bounds: np.ndarray) -> Optional[trimesh.Trimesh]:
        """Extract mesh portion within specified bounds"""
        try:
            # Simple bounding box extraction
            vertices = mesh.vertices
            faces = mesh.faces

            # Find vertices within bounds
            in_bounds = np.all(
                (vertices >= bounds[0]) & (vertices <= bounds[1]),
                axis=1
            )

            if not np.any(in_bounds):
                return None

            # Extract relevant faces
            relevant_faces = []
            vertex_map = {}
            new_vertices = []

            for face in faces:
                if np.any(in_bounds[face]):
                    new_face = []
                    for vertex_idx in face:
                        if vertex_idx not in vertex_map:
                            vertex_map[vertex_idx] = len(new_vertices)
                            new_vertices.append(vertices[vertex_idx])
                        new_face.append(vertex_map[vertex_idx])
                    relevant_faces.append(new_face)

            if len(new_vertices) == 0 or len(relevant_faces) == 0:
                return None

            # Create new mesh
            chunk_mesh = trimesh.Trimesh(
                vertices=np.array(new_vertices),
                faces=np.array(relevant_faces)
            )

            return chunk_mesh

        except Exception as e:
            print(f"Error extracting chunk mesh: {e}")
            return None

    def slice_multidirectional(self, mesh: trimesh.Trimesh,
                             params: SliceParameters) -> List[VolumeChunk]:
        """Perform multidirectional slicing like Fractal Cortex"""

        print(f"Starting multidirectional slicing with {len(self.slicing_directions)} directions...")

        # Validate directions for collision safety
        self.validate_directions(mesh)

        # Optimize slicing order
        self.optimize_slicing_order()

        # Create volume chunks
        chunks = self.create_volume_chunks(mesh)

        print(f"Created {len(chunks)} volume chunks")

        # Slice each chunk in parallel
        sliced_chunks = self._slice_chunks_parallel(chunks, params)

        print(f"Multidirectional slicing completed for {len(sliced_chunks)} chunks")
        return sliced_chunks

    def _slice_chunks_parallel(self, chunks: List[VolumeChunk],
                             params: SliceParameters) -> List[VolumeChunk]:
        """Slice all chunks in parallel"""

        with ThreadPoolExecutor(max_workers=4) as executor:
            futures = []

            for chunk in chunks:
                future = executor.submit(self._slice_single_chunk, chunk, params)
                futures.append((future, chunk))

            # Collect results
            sliced_chunks = []
            for future, original_chunk in futures:
                try:
                    chunk_layers = future.result()
                    original_chunk.layers = chunk_layers
                    sliced_chunks.append(original_chunk)
                except Exception as e:
                    print(f"Error slicing chunk {original_chunk.chunk_id}: {e}")

        return sliced_chunks

    def _slice_single_chunk(self, chunk: VolumeChunk,
                           params) -> List:
        """Slice a single chunk in its specified direction"""

        # Create simple parameters class if not available
        class SimpleParams:
            def __init__(self):
                self.layer_height = 0.2
                self.line_width = 0.4
                self.nozzle_diameter = 0.4
                self.print_speed = 50.0
                self.travel_speed = 120.0
                self.infill_density = 0.15
                self.curved_layers = True
                self.adaptive_layers = True

        # Use available parameters or create simple ones
        chunk_params = params if params else SimpleParams()

        # Use high-performance engine to slice this chunk
        layers = self.high_perf_engine.slice_mesh_parallel(
            chunk.mesh, "5axis", chunk_params, self.kinematics
        )

        return layers

    def generate_gcode(self, sliced_chunks: List[VolumeChunk]) -> str:
        """Generate G-code with reorientation commands between chunks"""

        gcode_lines = []
        gcode_lines.append("; Fractal Cortex Multidirectional G-code")
        gcode_lines.append("; Generated by Enhanced Python 5-Axis Slicer")
        gcode_lines.append("")

        for chunk in sliced_chunks:
            gcode_lines.append(f"; Chunk {chunk.chunk_id} - Direction: {chunk.direction.normal}")
            gcode_lines.append("")

            # Add reorientation commands
            gcode_lines.extend(self._generate_reorientation_gcode(chunk.direction))

            # Add layer G-code
            for layer in chunk.layers or []:
                gcode_lines.extend(self._generate_layer_gcode(layer))

        return "\n".join(gcode_lines)

    def _generate_reorientation_gcode(self, direction: SlicingDirection) -> List[str]:
        """Generate G-code commands to reorient the part"""

        # Calculate required rotations
        tool_angles = self._calculate_tool_angles(direction.normal)

        gcode = []
        gcode.append(f"; Reorienting for direction: {direction.normal}")

        if hasattr(self.kinematics.config, 'machine_type'):
            if self.kinematics.config.machine_type == "trunnion_table":
                gcode.append(f"G1 A{tool_angles[0]:.3f} C{tool_angles[1]:.3f} F1000")
            elif self.kinematics.config.machine_type == "swivel_head":
                gcode.append(f"G1 B{tool_angles[0]:.3f} C{tool_angles[1]:.3f} F1000")

        gcode.append("G4 P500 ; Dwell for stabilization")
        gcode.append("")

        return gcode

    def _calculate_tool_angles(self, surface_normal: np.ndarray) -> Tuple[float, float]:
        """Calculate tool rotation angles from surface normal"""

        # Convert surface normal to spherical coordinates
        x, y, z = surface_normal

        # Calculate A and C axis rotations
        a_angle = np.degrees(np.arctan2(y, z))
        c_angle = np.degrees(np.arctan2(x, np.sqrt(y*y + z*z)))

        return a_angle, c_angle

    def _generate_layer_gcode(self, layer) -> List[str]:
        """Generate G-code for a single layer"""

        gcode = []
        gcode.append(f"; Layer at Z{layer.z_height:.3f}")

        # Process contours
        for contour in layer.contours:
            gcode.extend(self._generate_toolpath_gcode(contour, is_perimeter=True))

        # Process infill
        for infill in layer.infill_paths:
            gcode.extend(self._generate_toolpath_gcode(infill, is_perimeter=False))

        return gcode

    def _generate_toolpath_gcode(self, toolpath, is_perimeter: bool = True) -> List[str]:
        """Generate G-code for a single toolpath"""

        gcode = []

        if len(toolpath.points) == 0:
            return gcode

        # Move to start position
        start_point = toolpath.points[0]
        gcode.append(f"G0 X{start_point[0]:.3f} Y{start_point[1]:.3f} Z{start_point[2]:.3f}")

        # Extrude along path
        feed_rate = getattr(toolpath, 'feed_rate', 50.0)
        for point in toolpath.points[1:]:
            gcode.append(f"G1 X{point[0]:.3f} Y{point[1]:.3f} Z{point[2]:.3f} F{feed_rate:.0f}")

        return gcode


def test_fractal_cortex_integration():
    """Test the Fractal Cortex integration"""

    print("Testing Fractal Cortex Multidirectional Slicing Integration")
    print("=" * 60)

    # Create test mesh
    cube = trimesh.creation.box(extents=[30, 30, 30])
    print(f"Created test cube: {len(cube.vertices)} vertices")

    # Initialize kinematics
    machine_configs = create_machine_configs()
    kinematics = FiveAxisKinematics(machine_configs["trunnion_table"])

    # Create multidirectional slicer
    slicer = MultidirectionalSlicer(kinematics)

    # Add slicing directions (like Fractal Cortex UI)
    print("Adding slicing directions...")

    # Direction 1: Normal to build plate (default)
    slicer.add_slicing_direction(np.array([0, 0, 1]), np.array([0, 0, 0]))

    # Direction 2: 45-degree angle
    slicer.add_slicing_direction(np.array([1, 0, 1]), np.array([0, 0, 15]))

    # Direction 3: Side direction
    slicer.add_slicing_direction(np.array([1, 1, 0]), np.array([15, 15, 15]))

    print(f"Added {len(slicer.slicing_directions)} slicing directions")

    # Create simple slice parameters
    class SimpleParams:
        def __init__(self):
            self.layer_height = 0.2
            self.infill_density = 0.15
            self.adaptive_layers = True

    params = SimpleParams()

    # Perform multidirectional slicing
    start_time = time.time()
    sliced_chunks = slicer.slice_multidirectional(cube, params)
    end_time = time.time()

    print(f"\nMultidirectional slicing completed in {end_time - start_time:.2f} seconds")
    print(f"Generated {len(sliced_chunks)} chunks with layers")

    # Generate G-code
    print("\nGenerating multidirectional G-code...")
    gcode = slicer.generate_gcode(sliced_chunks)

    # Save G-code
    with open("multidirectional_output.gcode", "w") as f:
        f.write(gcode)

    print(f"G-code saved to multidirectional_output.gcode ({len(gcode.split())} lines)")

    # Summary
    total_layers = sum(len(chunk.layers or []) for chunk in sliced_chunks)
    print(f"\nSummary:")
    print(f"  Chunks: {len(sliced_chunks)}")
    print(f"  Total layers: {total_layers}")
    print(f"  Directions: {len(slicer.slicing_directions)}")

    safe_directions = sum(1 for d in slicer.slicing_directions if d.safe)
    print(f"  Safe directions: {safe_directions}/{len(slicer.slicing_directions)}")


if __name__ == "__main__":
    test_fractal_cortex_integration()