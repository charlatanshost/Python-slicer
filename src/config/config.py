"""
Configuration settings for the 5-axis slicer
"""

import dataclasses
from typing import List, Tuple


@dataclasses.dataclass
class SlicerConfig:
    # Basic slicing parameters
    layer_height: float = 0.2
    first_layer_height: float = 0.3
    slicing_mode: str = '3axis'  # '3axis', '3plus2', '5axis'

    # Print settings
    print_temperature: int = 200
    bed_temperature: int = 60
    print_speed: float = 50.0  # mm/s
    travel_speed: float = 150.0  # mm/s

    # Extrusion settings
    nozzle_diameter: float = 0.4
    filament_diameter: float = 1.75
    extrusion_multiplier: float = 1.0
    retraction_distance: float = 4.0
    retraction_speed: float = 40.0

    # Perimeter settings
    perimeter_count: int = 2
    perimeter_overlap: float = 0.1  # fraction of nozzle width

    # Infill settings
    infill_density: float = 0.2  # 0-1
    infill_pattern: str = 'grid'  # 'grid', 'lines', 'triangles', 'gyroid'
    infill_angle: float = 45.0  # degrees

    # Support settings
    support_enabled: bool = False
    support_angle: float = 45.0  # degrees
    support_density: float = 0.15

    # 5-axis specific settings
    num_directions: int = 3  # for multidirectional slicing
    collision_detection: bool = True
    index_angles: List[Tuple[float, float]] = dataclasses.field(
        default_factory=lambda: [(0, 0), (45, 0), (0, 45), (45, 45)]
    )  # (A, B) axis angles for 3+2 mode

    # Machine settings
    bed_size_x: float = 200.0
    bed_size_y: float = 200.0
    bed_size_z: float = 200.0

    # Advanced settings
    enable_non_planar: bool = False
    non_planar_offset: float = 0.1
    variable_layer_height: bool = False
    # Fuzzy skin settings
    fuzzy_skin: bool = False
    fuzzy_skin_resolution: float = 0.5  # Distance between fuzzy points
    fuzzy_skin_z_max: float = 0.3  # Max Z displacement (formerly thickness)
    fuzzy_skin_z_min: float = 0.0  # Min Z displacement
    fuzzy_skin_connect_walls: bool = True
    fuzzy_skin_compensate_extrusion: bool = True
    fuzzy_skin_top_surface: bool = True  # Apply to top surfaces
    fuzzy_skin_lower_surface: bool = False  # Apply to lower surfaces (bridges)

    # Non-planar settings
    nonplanar_mode: str = 'planar'  # 'planar', '3axis_nonplanar', '5axis_nonplanar'
    max_slope_3axis: float = 45.0  # Maximum slope for 3-axis non-planar (degrees)
    nonplanar_grid_size: int = 100  # Grid resolution for height field generation
    surface_following: bool = True  # Whether to follow surface geometry in 5-axis mode
    collision_check_3axis: bool = True  # Enable collision checking for 3-axis non-planar

    def validate(self) -> bool:
        """Validate configuration parameters"""
        if self.layer_height <= 0:
            raise ValueError("Layer height must be positive")
        if self.nozzle_diameter <= 0:
            raise ValueError("Nozzle diameter must be positive")
        if not 0 <= self.infill_density <= 1:
            raise ValueError("Infill density must be between 0 and 1")
        if self.slicing_mode not in ['3axis', '3plus2', '5axis']:
            raise ValueError("Invalid slicing mode")
        if self.nonplanar_mode not in ['planar', '3axis_nonplanar', '5axis_nonplanar']:
            raise ValueError("Invalid non-planar mode")
        if not 0 <= self.max_slope_3axis <= 90:
            raise ValueError("3-axis max slope must be between 0 and 90 degrees")
        return True