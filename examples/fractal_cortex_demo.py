#!/usr/bin/env python3
"""
Fractal Cortex Multidirectional Slicing Demonstration
Shows how to implement key concepts from Fractal Cortex approach
"""

import numpy as np
import trimesh
import time
from typing import List, Dict, Tuple
from dataclasses import dataclass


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
    vertices: np.ndarray
    faces: np.ndarray
    direction: SlicingDirection
    bounds: np.ndarray
    chunk_id: int
    layer_count: int = 0


@dataclass
class SimpleToolpath:
    """Simple toolpath representation"""
    points: List[List[float]]
    feed_rate: float = 50.0


class FractalCortexDemo:
    """Demonstrates Fractal Cortex multidirectional slicing concepts"""

    def __init__(self):
        self.slicing_directions = []
        self.safety_margin = 5.0  # mm safety margin for collision detection

    def add_slicing_direction(self, normal: np.ndarray, position: np.ndarray) -> int:
        """Add a new slicing direction (like Fractal Cortex UI)"""
        direction = SlicingDirection(
            normal=normal / np.linalg.norm(normal),  # Normalize
            position=position,
            priority=len(self.slicing_directions)
        )

        self.slicing_directions.append(direction)
        print(f"Added slicing direction {len(self.slicing_directions)}: {direction.normal}")
        return len(self.slicing_directions) - 1

    def validate_directions_for_collisions(self, mesh: trimesh.Trimesh):
        """Validate all slicing directions for collision safety"""
        print("Validating slicing directions for collision safety...")

        for i, direction in enumerate(self.slicing_directions):
            # Simplified collision check - in real implementation this would be more complex
            is_safe = self._check_direction_safety(direction, mesh)

            direction.safe = is_safe
            direction.color = "blue" if is_safe else "red"

            status = "SAFE" if is_safe else "UNSAFE - COLLISION RISK"
            print(f"  Direction {i+1}: {status}")

    def _check_direction_safety(self, direction: SlicingDirection, mesh: trimesh.Trimesh) -> bool:
        """Simple collision safety check"""
        # Check if slicing direction would cause nozzle to hit build plate
        angle_to_vertical = np.degrees(np.arccos(np.abs(np.dot(direction.normal, [0, 0, 1]))))

        # If angle is too steep, mark as unsafe
        if angle_to_vertical > 70:  # degrees
            return False

        # Check if direction would require impossible tool orientations
        if direction.position[2] < self.safety_margin:
            return False

        return True

    def optimize_slicing_order(self):
        """Automatically order slicing directions to avoid collisions"""
        print("Optimizing slicing order...")

        # Separate safe and unsafe directions
        safe_directions = [d for d in self.slicing_directions if d.safe]
        unsafe_directions = [d for d in self.slicing_directions if not d.safe]

        print(f"  Safe directions: {len(safe_directions)}")
        print(f"  Unsafe directions: {len(unsafe_directions)} (need adjustment)")

        # Prioritize safe directions first, ordered by angle from vertical
        for i, direction in enumerate(safe_directions):
            angle = np.degrees(np.arccos(np.abs(np.dot(direction.normal, [0, 0, 1]))))
            direction.priority = angle  # Lower angle = higher priority

        # Sort by priority
        self.slicing_directions = sorted(safe_directions, key=lambda d: d.priority)

        # Add unsafe directions at end for user to fix
        self.slicing_directions.extend(unsafe_directions)

        print("Slicing order optimized")

    def create_volume_chunks(self, mesh: trimesh.Trimesh) -> List[VolumeChunk]:
        """Divide mesh into sub-volumes for multidirectional slicing"""
        print(f"Creating volume chunks from mesh with {len(mesh.vertices)} vertices...")

        chunks = []
        safe_directions = [d for d in self.slicing_directions if d.safe]

        if len(safe_directions) == 0:
            print("No safe directions available!")
            return chunks

        # Divide mesh spatially based on number of directions
        bounds = mesh.bounds
        mesh_size = bounds[1] - bounds[0]

        for i, direction in enumerate(safe_directions):
            # Create chunk bounds (simplified spatial division)
            chunk_bounds = self._calculate_chunk_bounds(bounds, i, len(safe_directions))

            # Extract vertices in this chunk
            chunk_vertices, chunk_faces = self._extract_chunk_geometry(
                mesh.vertices, mesh.faces, chunk_bounds
            )

            if len(chunk_vertices) > 0:
                chunk = VolumeChunk(
                    vertices=chunk_vertices,
                    faces=chunk_faces,
                    direction=direction,
                    bounds=chunk_bounds,
                    chunk_id=i
                )
                chunks.append(chunk)
                print(f"  Chunk {i}: {len(chunk_vertices)} vertices, direction {direction.normal}")

        return chunks

    def _calculate_chunk_bounds(self, mesh_bounds: np.ndarray, chunk_id: int, total_chunks: int) -> np.ndarray:
        """Calculate bounds for a specific chunk"""
        # Simple division along longest axis
        mesh_size = mesh_bounds[1] - mesh_bounds[0]
        longest_axis = np.argmax(mesh_size)

        # Divide along longest axis
        chunk_size = mesh_size[longest_axis] / total_chunks

        min_bound = mesh_bounds[0].copy()
        max_bound = mesh_bounds[1].copy()

        min_bound[longest_axis] = mesh_bounds[0][longest_axis] + chunk_id * chunk_size
        max_bound[longest_axis] = mesh_bounds[0][longest_axis] + (chunk_id + 1) * chunk_size

        return np.array([min_bound, max_bound])

    def _extract_chunk_geometry(self, vertices: np.ndarray, faces: np.ndarray, bounds: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """Extract vertices and faces within chunk bounds"""
        # Find vertices within bounds
        in_bounds = np.all(
            (vertices >= bounds[0]) & (vertices <= bounds[1]),
            axis=1
        )

        if not np.any(in_bounds):
            return np.array([]), np.array([])

        # Extract relevant faces
        vertex_map = {}
        new_vertices = []
        new_faces = []

        for face in faces:
            if np.any(in_bounds[face]):  # Face has at least one vertex in bounds
                new_face = []
                for vertex_idx in face:
                    if vertex_idx not in vertex_map:
                        vertex_map[vertex_idx] = len(new_vertices)
                        new_vertices.append(vertices[vertex_idx])
                    new_face.append(vertex_map[vertex_idx])
                new_faces.append(new_face)

        return np.array(new_vertices), np.array(new_faces)

    def slice_chunk_in_direction(self, chunk: VolumeChunk) -> List[SimpleToolpath]:
        """Slice a single chunk in its specified direction"""
        print(f"  Slicing chunk {chunk.chunk_id} in direction {chunk.direction.normal}")

        toolpaths = []

        if len(chunk.vertices) == 0:
            return toolpaths

        # Calculate layer heights for this direction
        # Project chunk bounds onto slicing direction
        projected_min = np.dot(chunk.bounds[0], chunk.direction.normal)
        projected_max = np.dot(chunk.bounds[1], chunk.direction.normal)

        layer_height = 0.2  # mm
        num_layers = max(1, int(abs(projected_max - projected_min) / layer_height))

        # Generate simplified toolpaths for each layer
        for layer_idx in range(num_layers):
            layer_z = projected_min + layer_idx * layer_height

            # Create simple toolpath (in real implementation this would be complex intersection calculation)
            if len(chunk.vertices) > 2:
                # Create perimeter toolpath from chunk bounds
                perimeter_points = self._create_simple_perimeter(chunk.bounds, layer_z, chunk.direction)

                if len(perimeter_points) > 0:
                    toolpath = SimpleToolpath(
                        points=perimeter_points,
                        feed_rate=50.0
                    )
                    toolpaths.append(toolpath)

        chunk.layer_count = len(toolpaths)
        print(f"    Generated {len(toolpaths)} toolpaths")
        return toolpaths

    def _create_simple_perimeter(self, bounds: np.ndarray, z_height: float, direction: SlicingDirection) -> List[List[float]]:
        """Create a simple perimeter toolpath"""
        # Create a simple rectangular perimeter
        min_bound, max_bound = bounds[0], bounds[1]

        # Create perimeter points
        points = [
            [min_bound[0], min_bound[1], z_height],
            [max_bound[0], min_bound[1], z_height],
            [max_bound[0], max_bound[1], z_height],
            [min_bound[0], max_bound[1], z_height],
            [min_bound[0], min_bound[1], z_height]  # Close the loop
        ]

        return points

    def generate_multidirectional_gcode(self, chunks: List[VolumeChunk], toolpaths_per_chunk: List[List[SimpleToolpath]]) -> str:
        """Generate G-code with reorientation commands between chunks"""
        print("Generating multidirectional G-code...")

        gcode_lines = [
            "; Fractal Cortex Style Multidirectional G-code",
            "; Generated by Python 5-Axis Slicer Demo",
            "; Each chunk uses a different slicing direction",
            "",
            "G21 ; Set units to millimeters",
            "G90 ; Use absolute positioning",
            "M104 S210 ; Set nozzle temperature",
            "M140 S60 ; Set bed temperature",
            "G28 ; Home all axes",
            ""
        ]

        for chunk_idx, (chunk, toolpaths) in enumerate(zip(chunks, toolpaths_per_chunk)):
            gcode_lines.extend([
                f"; === CHUNK {chunk_idx + 1} ===",
                f"; Slicing direction: {chunk.direction.normal}",
                f"; Vertices: {len(chunk.vertices)}, Toolpaths: {len(toolpaths)}",
                ""
            ])

            # Add reorientation G-code
            gcode_lines.extend(self._generate_reorientation_gcode(chunk.direction))

            # Add toolpath G-code
            for toolpath_idx, toolpath in enumerate(toolpaths):
                gcode_lines.extend([
                    f"; Toolpath {toolpath_idx + 1}",
                ])
                gcode_lines.extend(self._generate_toolpath_gcode(toolpath))

            gcode_lines.append("")

        gcode_lines.extend([
            "; End of print",
            "M104 S0 ; Turn off nozzle heater",
            "M140 S0 ; Turn off bed heater",
            "G28 X0 ; Home X axis",
            "M84 ; Disable motors"
        ])

        return "\n".join(gcode_lines)

    def _generate_reorientation_gcode(self, direction: SlicingDirection) -> List[str]:
        """Generate G-code commands to reorient the part (5-axis specific)"""
        # Calculate required rotations from surface normal
        normal = direction.normal

        # Convert to A and C axis rotations (simplified)
        a_angle = np.degrees(np.arctan2(normal[1], normal[2]))
        c_angle = np.degrees(np.arctan2(normal[0], np.sqrt(normal[1]**2 + normal[2]**2)))

        gcode = [
            f"; Reorienting for direction: [{normal[0]:.3f}, {normal[1]:.3f}, {normal[2]:.3f}]",
            f"G1 A{a_angle:.3f} C{c_angle:.3f} F1000 ; Rotate to new orientation",
            "G4 P500 ; Dwell for stabilization",
            "G92 E0 ; Reset extruder position",
        ]

        return gcode

    def _generate_toolpath_gcode(self, toolpath: SimpleToolpath) -> List[str]:
        """Generate G-code for a single toolpath"""
        gcode = []

        if len(toolpath.points) == 0:
            return gcode

        # Move to start position (rapid)
        start = toolpath.points[0]
        gcode.append(f"G0 X{start[0]:.3f} Y{start[1]:.3f} Z{start[2]:.3f}")

        # Extrude along path
        for point in toolpath.points[1:]:
            gcode.append(f"G1 X{point[0]:.3f} Y{point[1]:.3f} Z{point[2]:.3f} F{toolpath.feed_rate:.0f} E{len(gcode)*0.1:.3f}")

        return gcode

    def run_multidirectional_slicing_demo(self, mesh: trimesh.Trimesh):
        """Run complete Fractal Cortex style multidirectional slicing demo"""
        print("=" * 60)
        print("FRACTAL CORTEX MULTIDIRECTIONAL SLICING DEMO")
        print("=" * 60)
        print(f"Input mesh: {len(mesh.vertices)} vertices, {len(mesh.faces)} faces")
        print("")

        # Step 1: Define slicing directions (like Fractal Cortex UI)
        print("STEP 1: Defining slicing directions")
        print("-" * 30)

        # Direction 1: Normal to build plate (always first)
        self.add_slicing_direction(np.array([0, 0, 1]), np.array([0, 0, 0]))

        # Direction 2: 30-degree angle
        self.add_slicing_direction(np.array([0.5, 0, 0.866]), np.array([0, 0, 10]))

        # Direction 3: Side direction
        self.add_slicing_direction(np.array([1, 0, 0.3]), np.array([10, 0, 5]))

        print(f"Defined {len(self.slicing_directions)} slicing directions")
        print("")

        # Step 2: Validate for collision safety
        print("STEP 2: Collision safety validation")
        print("-" * 30)
        self.validate_directions_for_collisions(mesh)
        print("")

        # Step 3: Optimize slicing order
        print("STEP 3: Optimizing slicing order")
        print("-" * 30)
        self.optimize_slicing_order()
        print("")

        # Step 4: Create volume chunks
        print("STEP 4: Creating volume chunks")
        print("-" * 30)
        chunks = self.create_volume_chunks(mesh)
        print(f"Created {len(chunks)} volume chunks")
        print("")

        # Step 5: Slice each chunk in its direction
        print("STEP 5: Slicing chunks multidirectionally")
        print("-" * 30)

        start_time = time.time()
        all_toolpaths = []

        for chunk in chunks:
            toolpaths = self.slice_chunk_in_direction(chunk)
            all_toolpaths.append(toolpaths)

        slice_time = time.time() - start_time

        total_toolpaths = sum(len(tp_list) for tp_list in all_toolpaths)
        total_layers = sum(chunk.layer_count for chunk in chunks)

        print(f"Slicing completed in {slice_time:.2f} seconds")
        print(f"Total toolpaths generated: {total_toolpaths}")
        print(f"Total layers: {total_layers}")
        print("")

        # Step 6: Generate multidirectional G-code
        print("STEP 6: Generating multidirectional G-code")
        print("-" * 30)

        gcode = self.generate_multidirectional_gcode(chunks, all_toolpaths)
        gcode_file = "fractal_cortex_demo.gcode"

        with open(gcode_file, "w") as f:
            f.write(gcode)

        gcode_lines = len(gcode.split('\n'))
        print(f"G-code saved to {gcode_file}")
        print(f"G-code lines: {gcode_lines}")
        print("")

        # Summary
        print("=" * 60)
        print("MULTIDIRECTIONAL SLICING SUMMARY")
        print("=" * 60)
        print(f"Slicing directions: {len(self.slicing_directions)}")
        print(f"Safe directions: {len([d for d in self.slicing_directions if d.safe])}")
        print(f"Volume chunks: {len(chunks)}")
        print(f"Total toolpaths: {total_toolpaths}")
        print(f"Total layers: {total_layers}")
        print(f"Processing time: {slice_time:.2f} seconds")
        print("")
        print("Key Fractal Cortex concepts demonstrated:")
        print("+ Multidirectional chunk-based slicing")
        print("+ Collision detection and safety validation")
        print("+ Automatic slicing order optimization")
        print("+ Part reorientation between chunks")
        print("+ 5-axis G-code generation")
        print("")
        print("This approach minimizes support structures and enhances")
        print("part strength through varied layer orientations!")


def main():
    """Run the Fractal Cortex demonstration"""

    # Create test models
    print("Creating test geometry...")

    # Create a more complex test shape
    cylinder = trimesh.creation.cylinder(radius=8, height=20, sections=12)
    box = trimesh.creation.box(extents=[16, 16, 8])
    box.apply_translation([0, 0, 10])

    # Combine shapes
    combined = trimesh.util.concatenate([cylinder, box])

    print(f"Created combined geometry: {len(combined.vertices)} vertices, {len(combined.faces)} faces")

    # Run demonstration
    demo = FractalCortexDemo()
    demo.run_multidirectional_slicing_demo(combined)

    print("Demo completed! Check fractal_cortex_demo.gcode for results.")


if __name__ == "__main__":
    main()