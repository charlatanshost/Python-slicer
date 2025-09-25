"""
Toolpath generation for perimeters, infill, and advanced features
"""

import numpy as np
from shapely.geometry import Polygon, LineString, Point, MultiPolygon
from shapely.ops import unary_union
import math
from typing import List, Tuple, Dict, Any, Optional

# Handle imports for both relative and direct usage
try:
    from ..config.config import SlicerConfig
except ImportError:
    # Fallback for direct usage
    import sys
    from pathlib import Path
    sys.path.append(str(Path(__file__).parent.parent))
    from config.config import SlicerConfig


class ToolpathGenerator:
    def __init__(self, config: SlicerConfig):
        self.config = config

    def generate_layer_toolpaths(self, polygons: List[Polygon], z_height: float) -> Dict[str, List]:
        """
        Generate complete toolpaths for a layer

        Args:
            polygons: List of shapely polygons for this layer
            z_height: Z height of the layer

        Returns:
            Dictionary containing perimeters, infill, and other toolpaths
        """
        toolpaths = {
            'perimeters': [],
            'infill': [],
            'travel': [],
            'support': []
        }

        for polygon in polygons:
            if not polygon.is_valid or polygon.is_empty:
                continue

            # Generate perimeters
            perimeter_paths = self._generate_perimeters(polygon, z_height)
            toolpaths['perimeters'].extend(perimeter_paths)

            # Generate infill for innermost area
            if perimeter_paths:
                inner_polygon = self._get_inner_polygon(polygon, self.config.perimeter_count)
                if inner_polygon and not inner_polygon.is_empty:
                    infill_paths = self._generate_infill(inner_polygon, z_height)
                    toolpaths['infill'].extend(infill_paths)

        # Generate travel moves between features
        toolpaths['travel'] = self._generate_travel_moves(toolpaths['perimeters'] + toolpaths['infill'])

        return toolpaths

    def generate_directional_toolpaths(self, polygons: List[Polygon], direction: np.ndarray,
                                     plane_origin: np.ndarray) -> Dict[str, List]:
        """
        Generate toolpaths for directional (5-axis) slicing

        Args:
            polygons: Polygons in the slicing plane
            direction: Normal direction of the slicing plane
            plane_origin: Origin point of the slicing plane

        Returns:
            Dictionary containing 5-axis toolpaths
        """
        # For now, generate basic toolpaths and add direction information
        # Future: implement full 5-axis inverse kinematics

        toolpaths = {
            'perimeters': [],
            'infill': [],
            'direction': direction.tolist(),
            'plane_origin': plane_origin.tolist()
        }

        for polygon in polygons:
            if not polygon.is_valid or polygon.is_empty:
                continue

            # Generate perimeters with direction info
            perimeter_paths = self._generate_directional_perimeters(polygon, direction, plane_origin)
            toolpaths['perimeters'].extend(perimeter_paths)

            # Generate directional infill
            inner_polygon = self._get_inner_polygon(polygon, self.config.perimeter_count)
            if inner_polygon and not inner_polygon.is_empty:
                infill_paths = self._generate_directional_infill(inner_polygon, direction, plane_origin)
                toolpaths['infill'].extend(infill_paths)

        return toolpaths

    def _generate_perimeters(self, polygon: Polygon, z_height: float) -> List[Dict[str, Any]]:
        """Generate perimeter toolpaths for a polygon"""
        perimeters = []
        current_polygon = polygon

        for i in range(self.config.perimeter_count):
            if current_polygon.is_empty or not current_polygon.is_valid:
                break

            # Get perimeter path
            coords = list(current_polygon.exterior.coords)
            if len(coords) < 3:
                break

            # Create toolpath
            path_points = []
            for coord in coords:
                path_points.append({
                    'x': coord[0],
                    'y': coord[1],
                    'z': z_height,
                    'extrude': True
                })

            perimeter = {
                'type': 'perimeter',
                'index': i,
                'points': path_points,
                'is_outer': i == 0
            }
            perimeters.append(perimeter)

            # Inset polygon for next perimeter
            inset_distance = self.config.nozzle_diameter * (1 - self.config.perimeter_overlap)
            current_polygon = current_polygon.buffer(-inset_distance)

            if isinstance(current_polygon, MultiPolygon):
                # Take the largest polygon if multiple result
                areas = [p.area for p in current_polygon.geoms]
                current_polygon = current_polygon.geoms[np.argmax(areas)]

        return perimeters

    def _generate_infill(self, polygon: Polygon, z_height: float) -> List[Dict[str, Any]]:
        """Generate infill toolpaths for a polygon"""
        if self.config.infill_density <= 0:
            return []

        infill_paths = []

        if self.config.infill_pattern == 'lines':
            infill_paths = self._generate_line_infill(polygon, z_height)
        elif self.config.infill_pattern == 'grid':
            infill_paths = self._generate_grid_infill(polygon, z_height)
        elif self.config.infill_pattern == 'triangles':
            infill_paths = self._generate_triangle_infill(polygon, z_height)
        elif self.config.infill_pattern == 'gyroid':
            infill_paths = self._generate_gyroid_infill(polygon, z_height)
        else:
            # Default to lines
            infill_paths = self._generate_line_infill(polygon, z_height)

        return infill_paths

    def _generate_line_infill(self, polygon: Polygon, z_height: float) -> List[Dict[str, Any]]:
        """Generate line infill pattern"""
        if polygon.is_empty:
            return []

        # Calculate line spacing
        line_spacing = self.config.nozzle_diameter / self.config.infill_density

        # Get polygon bounds
        bounds = polygon.bounds
        angle_rad = math.radians(self.config.infill_angle)

        # Generate parallel lines
        infill_lines = []

        # Create rotated coordinate system
        cos_a, sin_a = math.cos(angle_rad), math.sin(angle_rad)

        # Transform polygon to rotated coordinates
        minx, miny, maxx, maxy = bounds
        width = maxx - minx
        height = maxy - miny

        # Extend bounds to ensure coverage after rotation
        diagonal = math.sqrt(width**2 + height**2)
        extended_bounds = diagonal

        # Generate lines in rotated space
        num_lines = int(extended_bounds / line_spacing) + 1
        start_offset = -extended_bounds / 2

        for i in range(num_lines):
            y_offset = start_offset + i * line_spacing

            # Create line in rotated coordinates
            line_start = [-extended_bounds, y_offset]
            line_end = [extended_bounds, y_offset]

            # Rotate back to original coordinates
            x1 = line_start[0] * cos_a - line_start[1] * sin_a + (minx + maxx) / 2
            y1 = line_start[0] * sin_a + line_start[1] * cos_a + (miny + maxy) / 2
            x2 = line_end[0] * cos_a - line_end[1] * sin_a + (minx + maxx) / 2
            y2 = line_end[0] * sin_a + line_end[1] * cos_a + (miny + maxy) / 2

            line = LineString([(x1, y1), (x2, y2)])

            # Intersect with polygon
            intersection = polygon.intersection(line)

            if intersection.is_empty:
                continue

            # Convert intersection to toolpath points
            if hasattr(intersection, 'geoms'):
                # Multiple line segments
                for geom in intersection.geoms:
                    if isinstance(geom, LineString):
                        self._add_linestring_to_infill(geom, z_height, infill_lines)
            elif isinstance(intersection, LineString):
                self._add_linestring_to_infill(intersection, z_height, infill_lines)

        return infill_lines

    def _generate_grid_infill(self, polygon: Polygon, z_height: float) -> List[Dict[str, Any]]:
        """Generate grid infill pattern"""
        # Generate lines at two perpendicular angles
        angle1 = self.config.infill_angle
        angle2 = self.config.infill_angle + 90

        # Temporarily change angle for second set
        original_angle = self.config.infill_angle

        self.config.infill_angle = angle1
        lines1 = self._generate_line_infill(polygon, z_height)

        self.config.infill_angle = angle2
        lines2 = self._generate_line_infill(polygon, z_height)

        # Restore original angle
        self.config.infill_angle = original_angle

        return lines1 + lines2

    def _generate_triangle_infill(self, polygon: Polygon, z_height: float) -> List[Dict[str, Any]]:
        """Generate triangular infill pattern"""
        # Generate lines at three 60-degree angles
        angles = [self.config.infill_angle, self.config.infill_angle + 60, self.config.infill_angle + 120]
        all_lines = []

        original_angle = self.config.infill_angle

        for angle in angles:
            self.config.infill_angle = angle
            lines = self._generate_line_infill(polygon, z_height)
            all_lines.extend(lines)

        self.config.infill_angle = original_angle
        return all_lines

    def _generate_gyroid_infill(self, polygon: Polygon, z_height: float) -> List[Dict[str, Any]]:
        """Generate gyroid infill pattern (simplified implementation)"""
        # For now, implement as crossed lines with phase shift
        # Future: implement true mathematical gyroid
        return self._generate_grid_infill(polygon, z_height)

    def _generate_directional_perimeters(self, polygon: Polygon, direction: np.ndarray,
                                       plane_origin: np.ndarray) -> List[Dict[str, Any]]:
        """Generate perimeters for directional slicing"""
        # For now, generate standard perimeters with direction metadata
        # Future: implement tilted perimeters following surface contours

        perimeters = self._generate_perimeters(polygon, 0)  # Z will be recalculated

        # Add direction information to each perimeter
        for perimeter in perimeters:
            perimeter['direction'] = direction.tolist()
            perimeter['plane_origin'] = plane_origin.tolist()
            perimeter['is_directional'] = True

        return perimeters

    def _generate_directional_infill(self, polygon: Polygon, direction: np.ndarray,
                                   plane_origin: np.ndarray) -> List[Dict[str, Any]]:
        """Generate infill for directional slicing"""
        # Generate standard infill with direction metadata
        infill = self._generate_infill(polygon, 0)

        # Add direction information
        for path in infill:
            path['direction'] = direction.tolist()
            path['plane_origin'] = plane_origin.tolist()
            path['is_directional'] = True

        return infill

    def _add_linestring_to_infill(self, linestring: LineString, z_height: float,
                                 infill_lines: List[Dict[str, Any]]):
        """Convert LineString to infill toolpath"""
        coords = list(linestring.coords)
        if len(coords) < 2:
            return

        points = []
        for coord in coords:
            points.append({
                'x': coord[0],
                'y': coord[1],
                'z': z_height,
                'extrude': True
            })

        infill_path = {
            'type': 'infill',
            'pattern': self.config.infill_pattern,
            'points': points
        }

        infill_lines.append(infill_path)

    def _get_inner_polygon(self, polygon: Polygon, perimeter_count: int) -> Optional[Polygon]:
        """Get the inner polygon after removing perimeters"""
        current_polygon = polygon
        inset_distance = self.config.nozzle_diameter * (1 - self.config.perimeter_overlap)

        for _ in range(perimeter_count):
            current_polygon = current_polygon.buffer(-inset_distance)

            if current_polygon.is_empty:
                return None

            if isinstance(current_polygon, MultiPolygon):
                # Take the largest polygon
                areas = [p.area for p in current_polygon.geoms]
                current_polygon = current_polygon.geoms[np.argmax(areas)]

        return current_polygon if current_polygon.area > 1e-6 else None

    def _generate_travel_moves(self, all_paths: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Generate optimized travel moves between toolpaths"""
        # Simple implementation: connect end of one path to start of next
        # Future: implement more sophisticated travel optimization

        travel_moves = []

        for i in range(len(all_paths) - 1):
            current_path = all_paths[i]
            next_path = all_paths[i + 1]

            if not current_path['points'] or not next_path['points']:
                continue

            # Get end point of current path and start point of next path
            end_point = current_path['points'][-1]
            start_point = next_path['points'][0]

            # Create travel move
            travel = {
                'type': 'travel',
                'points': [
                    {
                        'x': end_point['x'],
                        'y': end_point['y'],
                        'z': end_point['z'],
                        'extrude': False
                    },
                    {
                        'x': start_point['x'],
                        'y': start_point['y'],
                        'z': start_point['z'],
                        'extrude': False
                    }
                ]
            }

            travel_moves.append(travel)

        return travel_moves

    def generate_3axis_nonplanar_toolpaths(self, polygons: List[Polygon],
                                         height_field: Optional[np.ndarray] = None) -> Dict[str, List]:
        """
        Generate toolpaths for 3-axis non-planar slicing

        Args:
            polygons: List of shapely polygons for this layer
            height_field: Optional height field for curved layers

        Returns:
            Dictionary containing non-planar toolpaths
        """
        toolpaths = {
            'perimeters': [],
            'infill': [],
            'travel': [],
            'mode': '3axis_nonplanar'
        }

        for polygon in polygons:
            if not polygon.is_valid or polygon.is_empty:
                continue

            # Generate curved perimeters
            perimeter_paths = self._generate_curved_perimeters(polygon, height_field)
            toolpaths['perimeters'].extend(perimeter_paths)

            # Generate curved infill
            inner_polygon = self._get_inner_polygon(polygon, self.config.perimeter_count)
            if inner_polygon and not inner_polygon.is_empty:
                infill_paths = self._generate_curved_infill(inner_polygon, height_field)
                toolpaths['infill'].extend(infill_paths)

        # Generate travel moves for curved paths
        toolpaths['travel'] = self._generate_travel_moves(toolpaths['perimeters'] + toolpaths['infill'])

        return toolpaths

    def _generate_curved_perimeters(self, polygon: Polygon,
                                  height_field: Optional[np.ndarray] = None) -> List[Dict[str, Any]]:
        """Generate perimeter toolpaths that follow a curved height field"""
        perimeters = []
        current_polygon = polygon

        for i in range(self.config.perimeter_count):
            if current_polygon.is_empty or not current_polygon.is_valid:
                break

            # Get perimeter coordinates
            coords = list(current_polygon.exterior.coords)
            if len(coords) < 3:
                break

            # Create curved toolpath points
            path_points = []
            for coord in coords:
                x, y = coord[0], coord[1]

                # Get Z height from height field or use default
                if height_field is not None:
                    z = self._interpolate_height_from_field(x, y, height_field)
                else:
                    z = 0.0  # Default flat

                path_points.append({
                    'x': x,
                    'y': y,
                    'z': z,
                    'extrude': True
                })

            perimeter = {
                'type': 'perimeter',
                'index': i,
                'points': path_points,
                'is_outer': i == 0,
                'is_curved': height_field is not None
            }
            perimeters.append(perimeter)

            # Inset for next perimeter
            inset_distance = self.config.nozzle_diameter * (1 - self.config.perimeter_overlap)
            current_polygon = current_polygon.buffer(-inset_distance)

            if isinstance(current_polygon, MultiPolygon):
                areas = [p.area for p in current_polygon.geoms]
                current_polygon = current_polygon.geoms[np.argmax(areas)]

        return perimeters

    def _generate_curved_infill(self, polygon: Polygon,
                              height_field: Optional[np.ndarray] = None) -> List[Dict[str, Any]]:
        """Generate infill toolpaths that follow a curved height field"""
        if self.config.infill_density <= 0:
            return []

        # Generate flat infill first
        flat_infill = self._generate_infill(polygon, 0.0)

        # Apply height field to infill points
        if height_field is not None:
            for infill_path in flat_infill:
                for point in infill_path['points']:
                    point['z'] = self._interpolate_height_from_field(
                        point['x'], point['y'], height_field
                    )
                infill_path['is_curved'] = True

        return flat_infill

    def _interpolate_height_from_field(self, x: float, y: float,
                                     height_field: np.ndarray,
                                     bounds: Optional[Tuple[float, float, float, float]] = None) -> float:
        """
        Interpolate height from height field at given X,Y coordinates

        Args:
            x, y: Coordinates to interpolate
            height_field: 2D array of height values
            bounds: Optional bounds (minx, miny, maxx, maxy)

        Returns:
            Interpolated height value
        """
        if bounds is None:
            # Use default bounds - this should be passed from the calling context
            # For now, assume a reasonable default
            bounds = (-100, -100, 100, 100)

        minx, miny, maxx, maxy = bounds
        grid_height, grid_width = height_field.shape

        # Convert world coordinates to grid coordinates
        grid_x = (x - minx) / (maxx - minx) * (grid_width - 1)
        grid_y = (y - miny) / (maxy - miny) * (grid_height - 1)

        # Clamp to valid range
        grid_x = max(0, min(grid_width - 1, grid_x))
        grid_y = max(0, min(grid_height - 1, grid_y))

        # Bilinear interpolation
        x0, x1 = int(grid_x), min(int(grid_x) + 1, grid_width - 1)
        y0, y1 = int(grid_y), min(int(grid_y) + 1, grid_height - 1)

        fx = grid_x - x0
        fy = grid_y - y0

        # Get corner values
        h00 = height_field[y0, x0]
        h10 = height_field[y0, x1]
        h01 = height_field[y1, x0]
        h11 = height_field[y1, x1]

        # Interpolate
        h0 = h00 * (1 - fx) + h10 * fx
        h1 = h01 * (1 - fx) + h11 * fx
        height = h0 * (1 - fy) + h1 * fy

        return float(height)