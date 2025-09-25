"""
5-Axis Kinematics and Tool Head Control for Trunnion and Swivel Configurations
Implements forward/inverse kinematics for 5-axis FDM printers with rotary axes
"""

import numpy as np
import math
from typing import Tuple, List, Dict, Optional
from dataclasses import dataclass
from scipy.spatial.transform import Rotation


@dataclass
class AxisLimits:
    """Defines motion limits for each axis"""
    x_min: float = -100.0
    x_max: float = 100.0
    y_min: float = -100.0
    y_max: float = 100.0
    z_min: float = 0.0
    z_max: float = 200.0
    a_min: float = -90.0  # Tilt axis (degrees)
    a_max: float = 90.0
    b_min: float = -180.0  # Rotation axis (degrees)
    b_max: float = 180.0


@dataclass
class MachineConfig:
    """5-axis machine configuration"""
    machine_type: str = "trunnion_table"  # "trunnion_table", "swivel_head", "dual_rotary"
    axis_limits: AxisLimits = None
    tool_length: float = 50.0  # Tool offset from pivot point (mm)
    nozzle_diameter: float = 0.4
    max_feed_rate: float = 150.0  # mm/s
    max_acceleration: float = 3000.0  # mm/s²

    def __post_init__(self):
        if self.axis_limits is None:
            self.axis_limits = AxisLimits()


class FiveAxisKinematics:
    """Core 5-axis kinematics engine for tool head positioning"""

    def __init__(self, config: MachineConfig):
        self.config = config
        self.current_position = np.array([0.0, 0.0, 0.0, 0.0, 0.0])  # X,Y,Z,A,B
        self.tool_offset = np.array([0.0, 0.0, -config.tool_length])

    def forward_kinematics(self, joint_angles: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """
        Convert joint positions to tool tip position and orientation

        Args:
            joint_angles: [X, Y, Z, A, B] positions/angles

        Returns:
            tool_position: [x, y, z] tool tip position
            tool_orientation: 3x3 rotation matrix for tool orientation
        """
        x, y, z, a_deg, b_deg = joint_angles

        # Convert angles to radians
        a_rad = math.radians(a_deg)
        b_rad = math.radians(b_deg)

        # Build rotation matrices
        if self.config.machine_type == "trunnion_table":
            # Table tilts (A) around X, rotates (B) around Z
            R_a = Rotation.from_euler('x', a_rad).as_matrix()
            R_b = Rotation.from_euler('z', b_rad).as_matrix()
            R_total = R_b @ R_a

        elif self.config.machine_type == "swivel_head":
            # Head tilts (A) around Y, swivels (B) around Z
            R_a = Rotation.from_euler('y', a_rad).as_matrix()
            R_b = Rotation.from_euler('z', b_rad).as_matrix()
            R_total = R_a @ R_b

        else:  # dual_rotary
            # Two rotary axes around X and Y
            R_a = Rotation.from_euler('x', a_rad).as_matrix()
            R_b = Rotation.from_euler('y', b_rad).as_matrix()
            R_total = R_a @ R_b

        # Calculate tool tip position
        tool_vector = R_total @ self.tool_offset
        tool_position = np.array([x, y, z]) + tool_vector

        return tool_position, R_total

    def inverse_kinematics(self, target_position: np.ndarray,
                          target_normal: np.ndarray) -> Optional[np.ndarray]:
        """
        Calculate joint angles to reach target position with tool aligned to surface normal

        Args:
            target_position: [x, y, z] desired tool tip position
            target_normal: [nx, ny, nz] surface normal for tool alignment

        Returns:
            joint_angles: [X, Y, Z, A, B] or None if unreachable
        """
        target_normal = target_normal / np.linalg.norm(target_normal)

        # Calculate required tool orientation (Z-axis aligned to surface normal)
        tool_z = -target_normal  # Tool points into surface

        # Choose appropriate X and Y axes for tool frame
        if abs(tool_z[2]) < 0.99:
            tool_x = np.cross([0, 0, 1], tool_z)
            tool_x /= np.linalg.norm(tool_x)
        else:
            tool_x = np.cross([1, 0, 0], tool_z)
            tool_x /= np.linalg.norm(tool_x)

        tool_y = np.cross(tool_z, tool_x)
        R_target = np.column_stack([tool_x, tool_y, tool_z])

        # Calculate joint angles based on machine type
        if self.config.machine_type == "trunnion_table":
            return self._ik_trunnion_table(target_position, R_target)
        elif self.config.machine_type == "swivel_head":
            return self._ik_swivel_head(target_position, R_target)
        else:
            return self._ik_dual_rotary(target_position, R_target)

    def _ik_trunnion_table(self, target_pos: np.ndarray,
                          target_rot: np.ndarray) -> Optional[np.ndarray]:
        """Inverse kinematics for trunnion table configuration"""
        # Extract A and B angles from rotation matrix
        # For trunnion: R = Rz(B) * Rx(A)

        # Calculate A angle (tilt around X)
        a_rad = math.atan2(target_rot[2, 1], target_rot[2, 2])
        a_deg = math.degrees(a_rad)

        # Calculate B angle (rotation around Z)
        cos_a = math.cos(a_rad)
        if abs(cos_a) < 1e-6:
            return None  # Singularity

        b_rad = math.atan2(-target_rot[2, 0], target_rot[2, 2] / cos_a)
        b_deg = math.degrees(b_rad)

        # Check axis limits
        if not self._check_axis_limits(a_deg, b_deg):
            return None

        # Calculate XYZ position accounting for tool offset
        R_ab = Rotation.from_euler('zx', [b_rad, a_rad]).as_matrix()
        tool_vector = R_ab @ self.tool_offset
        xyz_pos = target_pos - tool_vector

        return np.array([xyz_pos[0], xyz_pos[1], xyz_pos[2], a_deg, b_deg])

    def _ik_swivel_head(self, target_pos: np.ndarray,
                       target_rot: np.ndarray) -> Optional[np.ndarray]:
        """Inverse kinematics for swivel head configuration"""
        # For swivel head: R = Ry(A) * Rz(B)

        # Calculate A angle (tilt around Y)
        a_rad = math.atan2(-target_rot[2, 0], target_rot[2, 2])
        a_deg = math.degrees(a_rad)

        # Calculate B angle (swivel around Z)
        cos_a = math.cos(a_rad)
        if abs(cos_a) < 1e-6:
            return None

        b_rad = math.atan2(target_rot[1, 0], target_rot[0, 0])
        b_deg = math.degrees(b_rad)

        if not self._check_axis_limits(a_deg, b_deg):
            return None

        # Calculate XYZ position
        R_ab = Rotation.from_euler('yz', [a_rad, b_rad]).as_matrix()
        tool_vector = R_ab @ self.tool_offset
        xyz_pos = target_pos - tool_vector

        return np.array([xyz_pos[0], xyz_pos[1], xyz_pos[2], a_deg, b_deg])

    def _ik_dual_rotary(self, target_pos: np.ndarray,
                       target_rot: np.ndarray) -> Optional[np.ndarray]:
        """Inverse kinematics for dual rotary configuration"""
        # For dual rotary: R = Rx(A) * Ry(B)

        # Calculate angles from rotation matrix
        a_rad = math.atan2(target_rot[2, 1], target_rot[2, 2])
        a_deg = math.degrees(a_rad)

        b_rad = math.atan2(-target_rot[2, 0],
                          math.sqrt(target_rot[2, 1]**2 + target_rot[2, 2]**2))
        b_deg = math.degrees(b_rad)

        if not self._check_axis_limits(a_deg, b_deg):
            return None

        R_ab = Rotation.from_euler('xy', [a_rad, b_rad]).as_matrix()
        tool_vector = R_ab @ self.tool_offset
        xyz_pos = target_pos - tool_vector

        return np.array([xyz_pos[0], xyz_pos[1], xyz_pos[2], a_deg, b_deg])

    def _check_axis_limits(self, a_deg: float, b_deg: float) -> bool:
        """Check if angles are within machine limits"""
        limits = self.config.axis_limits
        return (limits.a_min <= a_deg <= limits.a_max and
                limits.b_min <= b_deg <= limits.b_max)

    def collision_check(self, joint_angles: np.ndarray,
                       obstacle_points: List[np.ndarray]) -> bool:
        """
        Basic collision detection between tool and obstacles

        Args:
            joint_angles: Current joint positions
            obstacle_points: List of 3D points representing obstacles

        Returns:
            True if collision detected, False otherwise
        """
        tool_pos, tool_rot = self.forward_kinematics(joint_angles)
        tool_radius = self.config.nozzle_diameter / 2 + 1.0  # Safety margin

        for obstacle in obstacle_points:
            distance = np.linalg.norm(tool_pos - obstacle)
            if distance < tool_radius:
                return True
        return False

    def interpolate_path(self, start_angles: np.ndarray, end_angles: np.ndarray,
                        num_steps: int = 50) -> List[np.ndarray]:
        """
        Generate smooth interpolated path between two joint configurations

        Args:
            start_angles: Starting joint angles [X,Y,Z,A,B]
            end_angles: Ending joint angles [X,Y,Z,A,B]
            num_steps: Number of interpolation steps

        Returns:
            List of intermediate joint angle configurations
        """
        path = []

        # Linear interpolation for XYZ
        xyz_start = start_angles[:3]
        xyz_end = end_angles[:3]

        # Spherical interpolation for rotations to avoid singularities
        rot_start = Rotation.from_euler('xy', start_angles[3:5], degrees=True)
        rot_end = Rotation.from_euler('xy', end_angles[3:5], degrees=True)

        for i in range(num_steps + 1):
            t = i / num_steps

            # Interpolate position
            xyz_interp = xyz_start + t * (xyz_end - xyz_start)

            # Spherical interpolation for rotation
            rot_interp = rot_start.slerp(rot_end, t)
            angles_interp = rot_interp.as_euler('xy', degrees=True)

            joint_config = np.concatenate([xyz_interp, angles_interp])
            path.append(joint_config)

        return path

    def calculate_feed_rate(self, start_angles: np.ndarray,
                           end_angles: np.ndarray, time_step: float) -> float:
        """
        Calculate appropriate feed rate considering all axis velocities

        Args:
            start_angles: Starting position
            end_angles: Ending position
            time_step: Time duration for move

        Returns:
            Feed rate in mm/s
        """
        # Calculate velocities for all axes
        delta = end_angles - start_angles
        velocities = np.abs(delta) / time_step

        # Linear axis velocities (mm/s)
        linear_vel = np.max(velocities[:3])

        # Rotational axis velocities (deg/s) - convert to equivalent linear
        # Assume 50mm effective radius for rotation effect
        equiv_radius = 50.0
        rot_vel_linear = np.max(velocities[3:5]) * math.pi / 180.0 * equiv_radius

        # Limit by maximum machine capabilities
        max_vel = min(self.config.max_feed_rate,
                     max(linear_vel, rot_vel_linear))

        return max_vel


class AdaptiveLayerHeight:
    """Implements adaptive layer height based on geometry complexity"""

    def __init__(self, base_height: float = 0.2, min_height: float = 0.05,
                 max_height: float = 0.4):
        self.base_height = base_height
        self.min_height = min_height
        self.max_height = max_height

    def calculate_curvature(self, mesh_vertices: np.ndarray,
                          mesh_faces: np.ndarray, vertex_idx: int) -> float:
        """
        Calculate local mesh curvature at a vertex

        Args:
            mesh_vertices: Nx3 array of vertex positions
            mesh_faces: Mx3 array of face indices
            vertex_idx: Index of vertex to analyze

        Returns:
            Curvature value (higher = more curved)
        """
        # Find faces containing this vertex
        face_mask = np.any(mesh_faces == vertex_idx, axis=1)
        adjacent_faces = mesh_faces[face_mask]

        if len(adjacent_faces) < 2:
            return 0.0

        # Calculate face normals
        normals = []
        for face in adjacent_faces:
            v0, v1, v2 = mesh_vertices[face]
            edge1 = v1 - v0
            edge2 = v2 - v0
            normal = np.cross(edge1, edge2)
            normal = normal / (np.linalg.norm(normal) + 1e-8)
            normals.append(normal)

        # Curvature as maximum angle between adjacent face normals
        max_angle = 0.0
        for i in range(len(normals)):
            for j in range(i + 1, len(normals)):
                dot_product = np.clip(np.dot(normals[i], normals[j]), -1, 1)
                angle = math.acos(abs(dot_product))
                max_angle = max(max_angle, angle)

        return max_angle

    def get_layer_height(self, curvature: float) -> float:
        """
        Calculate appropriate layer height based on local curvature

        Args:
            curvature: Local surface curvature (radians)

        Returns:
            Adaptive layer height
        """
        # Map curvature to layer height reduction
        # High curvature -> thinner layers for detail
        curvature_factor = min(curvature / (math.pi / 4), 1.0)  # Normalize to 0-1

        height_reduction = curvature_factor * 0.5  # Up to 50% reduction
        adaptive_height = self.base_height * (1.0 - height_reduction)

        # Clamp to limits
        return max(self.min_height, min(self.max_height, adaptive_height))


def create_machine_configs() -> Dict[str, MachineConfig]:
    """Create predefined machine configurations"""

    configs = {}

    # Trunnion table configuration (table rotates)
    configs["trunnion_table"] = MachineConfig(
        machine_type="trunnion_table",
        axis_limits=AxisLimits(
            x_min=-150, x_max=150,
            y_min=-150, y_max=150,
            z_min=0, z_max=200,
            a_min=-45, a_max=45,     # Limited tilt to avoid collisions
            b_min=-360, b_max=360    # Full rotation
        ),
        tool_length=60.0,
        max_feed_rate=100.0
    )

    # Swivel head configuration (head rotates)
    configs["swivel_head"] = MachineConfig(
        machine_type="swivel_head",
        axis_limits=AxisLimits(
            x_min=-100, x_max=100,
            y_min=-100, y_max=100,
            z_min=0, z_max=300,
            a_min=-90, a_max=90,     # Full tilt range
            b_min=-180, b_max=180    # Limited rotation
        ),
        tool_length=80.0,
        max_feed_rate=150.0
    )

    # Dual rotary (both axes rotate)
    configs["dual_rotary"] = MachineConfig(
        machine_type="dual_rotary",
        axis_limits=AxisLimits(
            x_min=-200, x_max=200,
            y_min=-200, y_max=200,
            z_min=0, z_max=250,
            a_min=-60, a_max=60,
            b_min=-60, b_max=60
        ),
        tool_length=70.0,
        max_feed_rate=120.0
    )

    return configs


# Example usage and testing
if __name__ == "__main__":
    # Create a trunnion table machine
    config = create_machine_configs()["trunnion_table"]
    kinematics = FiveAxisKinematics(config)

    # Test forward kinematics
    joint_angles = np.array([10.0, 20.0, 50.0, 15.0, 45.0])  # X,Y,Z,A,B
    tool_pos, tool_rot = kinematics.forward_kinematics(joint_angles)
    print(f"Tool position: {tool_pos}")
    print(f"Tool orientation:\n{tool_rot}")

    # Test inverse kinematics
    target_pos = np.array([15.0, 25.0, 40.0])
    target_normal = np.array([0.0, 0.0, -1.0])  # Vertical surface
    ik_result = kinematics.inverse_kinematics(target_pos, target_normal)

    if ik_result is not None:
        print(f"IK solution: {ik_result}")
        # Verify by forward kinematics
        verify_pos, verify_rot = kinematics.forward_kinematics(ik_result)
        print(f"Verification - position error: {np.linalg.norm(verify_pos - target_pos):.3f}mm")
    else:
        print("No IK solution found")

    # Test adaptive layer height
    adaptive = AdaptiveLayerHeight(base_height=0.2)

    # Test with different curvatures
    curvatures = [0.0, 0.1, 0.5, 1.0, 2.0]
    for curve in curvatures:
        height = adaptive.get_layer_height(curve)
        print(f"Curvature {curve:.1f} -> Layer height {height:.3f}mm")