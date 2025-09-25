#!/usr/bin/env python3
"""
Debug 5-axis polygon generation to see why layer lines extend beyond mesh geometry
"""

import sys
import os
from pathlib import Path

# Add src directory to Python path
src_path = Path(__file__).parent / "src"
sys.path.insert(0, str(src_path))

def debug_5axis_polygons():
    """Debug polygon generation in 5-axis slicing."""
    try:
        print("Debugging 5-axis polygon generation...")

        import trimesh
        from engines.nonplanar_slicer import NonPlanarSlicer
        from config.config import SlicerConfig

        # Load benchy
        benchy_path = Path("3dbenchy.stl")
        if not benchy_path.exists():
            print("ERROR - 3dbenchy.stl not found")
            return

        mesh = trimesh.load(str(benchy_path))
        print(f"Mesh bounds: {mesh.bounds}")
        print(f"Mesh size: {mesh.bounds[1] - mesh.bounds[0]}")

        # Create 5-axis non-planar slicer
        config = SlicerConfig()
        config.layer_height = 0.25
        config.nonplanar_mode = "5axis_nonplanar"

        slicer = NonPlanarSlicer(config)

        print("\n=== Testing 5-axis slicing ===")
        layers = slicer.slice_nonplanar(mesh, mode='5axis')

        print(f"Generated {len(layers)} layers")

        # Analyze first few layers in detail
        for i in range(min(5, len(layers))):
            layer = layers[i]
            print(f"\nLayer {i}:")
            print(f"  Keys: {list(layer.keys())}")
            print(f"  Z-height: {layer.get('z_height')}")
            print(f"  Mode: {layer.get('mode')}")

            if 'polygons' in layer:
                polygons = layer['polygons']
                print(f"  Polygons count: {len(polygons)}")

                for j, polygon in enumerate(polygons[:3]):  # First 3 polygons
                    print(f"    Polygon {j}: {type(polygon)}")

                    if hasattr(polygon, 'exterior'):
                        coords = list(polygon.exterior.coords)
                        print(f"      Exterior coords: {len(coords)} points")
                        if len(coords) > 0:
                            print(f"      First point: {coords[0]}")
                            print(f"      Last point: {coords[-1]}")

                            # Check bounds
                            x_coords = [c[0] for c in coords]
                            y_coords = [c[1] for c in coords]
                            print(f"      X range: {min(x_coords):.2f} to {max(x_coords):.2f}")
                            print(f"      Y range: {min(y_coords):.2f} to {max(y_coords):.2f}")

                            # Check if polygon is reasonable size
                            x_size = max(x_coords) - min(x_coords)
                            y_size = max(y_coords) - min(y_coords)
                            mesh_x_size = mesh.bounds[1][0] - mesh.bounds[0][0]
                            mesh_y_size = mesh.bounds[1][1] - mesh.bounds[0][1]

                            if x_size > mesh_x_size * 2 or y_size > mesh_y_size * 2:
                                print(f"      WARNING: Polygon too large! Polygon: {x_size:.1f}x{y_size:.1f}, Mesh: {mesh_x_size:.1f}x{mesh_y_size:.1f}")
                            else:
                                print(f"      OK: Polygon size reasonable: {x_size:.1f}x{y_size:.1f}")
                    else:
                        print(f"      No exterior attribute: {dir(polygon)}")

        print("\n=== Analysis complete ===")

    except Exception as e:
        print(f"ERROR: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    debug_5axis_polygons()