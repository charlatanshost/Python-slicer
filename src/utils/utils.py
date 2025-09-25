"""
Utility functions for collision detection, kinematics, and helper operations
"""

import numpy as np
import trimesh
from typing import Tuple, List, Optional
import math


class CollisionDetector:
    """Basic collision detection for 5-axis printing"""

    def __init__(self, bed_size: Tuple[float, float, float] = (200, 200, 200)):
        self.bed_size = bed_size

    def check_nozzle_collision(self, position: np.ndarray, direction: np.ndarray,
                             mesh: trimesh.Trimesh, nozzle_length: float = 20.0) -> bool:
        """
        Check if nozzle collides with mesh or bed

        Args:
            position: Nozzle tip position [x, y, z]
            direction: Nozzle direction vector
            mesh: The part being printed
            nozzle_length: Length of nozzle from tip to carriage

        Returns:
            True if collision detected
        """
        # Create nozzle as line segment
        nozzle_start = position
        nozzle_end = position + direction * nozzle_length

        # Check collision with mesh
        ray_origins = np.array([nozzle_start])
        ray_directions = np.array([direction])

        locations, index_ray, index_tri = mesh.ray.intersects_location(
            ray_origins=ray_origins,
            ray_directions=ray_directions
        )

        if len(locations) > 0:
            # Check if intersection is within nozzle length
            distances = np.linalg.norm(locations - nozzle_start, axis=1)
            if np.any(distances <= nozzle_length):
                return True

        # Check bed collision
        if position[2] < 0:  # Below bed
            return True

        # Check work envelope limits
        if (position[0] < 0 or position[0] > self.bed_size[0] or
            position[1] < 0 or position[1] > self.bed_size[1] or
            position[2] > self.bed_size[2]):
            return True

        return False


class KinematicsCalculator:
    """Inverse kinematics for 5-axis machines"""

    def __init__(self, machine_type: str = "trunnion"):
        """
        Initialize kinematics calculator

        Args:
            machine_type: Type of 5-axis machine ("trunnion", "swivel_head", etc.)
        """
        self.machine_type = machine_type

    def inverse_kinematics(self, target_position: np.ndarray,
                         target_direction: np.ndarray) -> Tuple[float, float, float, float, float]:
        """
        Calculate machine axes positions for desired nozzle position and orientation

        Args:
            target_position: Desired nozzle tip position [x, y, z]
            target_direction: Desired nozzle direction vector

        Returns:
            Tuple of (x, y, z, a, b) axis positions
        """
        if self.machine_type == "trunnion":
            return self._trunnion_ik(target_position, target_direction)
        elif self.machine_type == "swivel_head":
            return self._swivel_head_ik(target_position, target_direction)
        else:
            raise ValueError(f"Unknown machine type: {self.machine_type}")

    def _trunnion_ik(self, position: np.ndarray, direction: np.ndarray) -> Tuple[float, float, float, float, float]:
        """Inverse kinematics for trunnion-style machine"""
        # Simplified implementation
        # Real implementation would consider specific machine geometry

        x, y, z = position
        dx, dy, dz = direction

        # Calculate A and B angles from direction vector
        # A axis rotates around Y (tilt)
        a_angle = math.degrees(math.atan2(dx, dz))

        # B axis rotates around X (rotation)
        b_angle = math.degrees(math.atan2(dy, math.sqrt(dx*dx + dz*dz)))

        # Clamp to machine limits
        a_angle = max(-120, min(120, a_angle))
        b_angle = max(-120, min(120, b_angle))

        return x, y, z, a_angle, b_angle

    def _swivel_head_ik(self, position: np.ndarray, direction: np.ndarray) -> Tuple[float, float, float, float, float]:
        """Inverse kinematics for swivel head machine"""
        # Different kinematic chain than trunnion
        # This is a placeholder implementation

        x, y, z = position
        dx, dy, dz = direction

        # For swivel head, rotations are at the tool
        a_angle = math.degrees(math.atan2(dy, dz))
        b_angle = math.degrees(math.atan2(dx, math.sqrt(dy*dy + dz*dz)))

        a_angle = max(-90, min(90, a_angle))
        b_angle = max(-180, min(180, b_angle))

        return x, y, z, a_angle, b_angle


class GeometryUtils:
    """Utility functions for 3D geometry operations"""

    @staticmethod
    def normalize_vector(vector: np.ndarray) -> np.ndarray:
        """Normalize a vector to unit length"""
        norm = np.linalg.norm(vector)
        if norm == 0:
            return np.array([0, 0, 1])  # Default to Z-up
        return vector / norm

    @staticmethod
    def angle_between_vectors(v1: np.ndarray, v2: np.ndarray) -> float:
        """Calculate angle between two vectors in radians"""
        v1_norm = GeometryUtils.normalize_vector(v1)
        v2_norm = GeometryUtils.normalize_vector(v2)
        dot_product = np.clip(np.dot(v1_norm, v2_norm), -1.0, 1.0)
        return math.acos(dot_product)

    @staticmethod
    def rotation_matrix_from_vectors(from_vec: np.ndarray, to_vec: np.ndarray) -> np.ndarray:
        """Create rotation matrix to rotate from one vector to another"""
        from_vec = GeometryUtils.normalize_vector(from_vec)
        to_vec = GeometryUtils.normalize_vector(to_vec)

        # Handle parallel vectors
        if np.allclose(from_vec, to_vec):
            return np.eye(3)
        if np.allclose(from_vec, -to_vec):
            # Find perpendicular vector
            if abs(from_vec[0]) < 0.9:
                perp = np.array([1, 0, 0])
            else:
                perp = np.array([0, 1, 0])
            axis = np.cross(from_vec, perp)
            axis = GeometryUtils.normalize_vector(axis)
            return GeometryUtils.rotation_matrix_axis_angle(axis, math.pi)

        # General case using Rodrigues' rotation formula
        axis = np.cross(from_vec, to_vec)
        axis = GeometryUtils.normalize_vector(axis)
        angle = GeometryUtils.angle_between_vectors(from_vec, to_vec)

        return GeometryUtils.rotation_matrix_axis_angle(axis, angle)

    @staticmethod
    def rotation_matrix_axis_angle(axis: np.ndarray, angle: float) -> np.ndarray:
        """Create rotation matrix from axis and angle"""
        axis = GeometryUtils.normalize_vector(axis)
        cos_angle = math.cos(angle)
        sin_angle = math.sin(angle)
        one_minus_cos = 1 - cos_angle

        x, y, z = axis

        return np.array([
            [cos_angle + x*x*one_minus_cos, x*y*one_minus_cos - z*sin_angle, x*z*one_minus_cos + y*sin_angle],
            [y*x*one_minus_cos + z*sin_angle, cos_angle + y*y*one_minus_cos, y*z*one_minus_cos - x*sin_angle],
            [z*x*one_minus_cos - y*sin_angle, z*y*one_minus_cos + x*sin_angle, cos_angle + z*z*one_minus_cos]
        ])

    @staticmethod
    def project_point_to_plane(point: np.ndarray, plane_origin: np.ndarray,
                              plane_normal: np.ndarray) -> np.ndarray:
        """Project a point onto a plane"""
        plane_normal = GeometryUtils.normalize_vector(plane_normal)
        vec_to_point = point - plane_origin
        distance_to_plane = np.dot(vec_to_point, plane_normal)
        return point - distance_to_plane * plane_normal

    @staticmethod
    def transform_coordinates(points: np.ndarray, origin: np.ndarray,
                            x_axis: np.ndarray, y_axis: np.ndarray) -> np.ndarray:
        """Transform points to local coordinate system"""
        x_axis = GeometryUtils.normalize_vector(x_axis)
        y_axis = GeometryUtils.normalize_vector(y_axis)
        z_axis = np.cross(x_axis, y_axis)
        z_axis = GeometryUtils.normalize_vector(z_axis)

        # Create transformation matrix
        transform_matrix = np.column_stack([x_axis, y_axis, z_axis])

        # Transform points
        centered_points = points - origin
        return np.dot(centered_points, transform_matrix)


class PathOptimizer:
    """Optimize toolpaths for efficiency and quality"""

    @staticmethod
    def optimize_travel_order(paths: List[List[np.ndarray]]) -> List[int]:
        """
        Optimize the order of paths to minimize travel distance
        Simple nearest-neighbor approach

        Args:
            paths: List of toolpaths, each is a list of points

        Returns:
            Optimized order indices
        """
        if len(paths) <= 1:
            return list(range(len(paths)))

        # Get start points of each path
        start_points = [path[0] if path else np.zeros(3) for path in paths]

        # Nearest neighbor optimization
        visited = [False] * len(paths)
        order = []
        current_pos = np.zeros(3)  # Start at origin

        for _ in range(len(paths)):
            best_idx = -1
            best_distance = float('inf')

            for i, start_point in enumerate(start_points):
                if visited[i]:
                    continue

                distance = np.linalg.norm(current_pos - start_point)
                if distance < best_distance:
                    best_distance = distance
                    best_idx = i

            if best_idx >= 0:
                visited[best_idx] = True
                order.append(best_idx)
                # Update current position to end of this path
                if paths[best_idx]:
                    current_pos = paths[best_idx][-1]

        return order

    @staticmethod
    def smooth_path(points: List[np.ndarray], smoothing_factor: float = 0.5) -> List[np.ndarray]:
        """
        Smooth a toolpath using simple averaging

        Args:
            points: List of 3D points
            smoothing_factor: Amount of smoothing (0-1)

        Returns:
            Smoothed path points
        """
        if len(points) <= 2:
            return points

        smoothed = [points[0]]  # Keep first point

        for i in range(1, len(points) - 1):
            # Average with neighbors
            prev_point = points[i - 1]
            curr_point = points[i]
            next_point = points[i + 1]

            averaged = (prev_point + curr_point + next_point) / 3
            smoothed_point = curr_point + smoothing_factor * (averaged - curr_point)
            smoothed.append(smoothed_point)

        smoothed.append(points[-1])  # Keep last point
        return smoothed