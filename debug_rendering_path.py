#!/usr/bin/env python3
"""
Debug the exact rendering path for 5-axis layers to see why lines extend beyond geometry
"""

import sys
import os
from pathlib import Path

# Add src directory to Python path
src_path = Path(__file__).parent / "src"
sys.path.insert(0, str(src_path))

def debug_rendering():
    """Debug the exact rendering path."""
    try:
        print("Testing rendering path for 5-axis layers...")

        from PyQt6.QtWidgets import QApplication
        from PyQt6.QtCore import QTimer
        from gui.clean_slicer_gui import Clean5AxisSlicerGUI
        import trimesh
        import matplotlib.pyplot as plt
        import numpy as np

        # Create minimal test
        app = QApplication(sys.argv)
        window = Clean5AxisSlicerGUI()

        # Load benchy
        mesh = trimesh.load("3dbenchy.stl")
        window.mesh = mesh
        window.original_mesh = mesh.copy()

        # Setup 5-axis mode
        window.current_mode = "5axis"
        window.mode_5axis.setChecked(True)

        # Set non-planar mode
        for i in range(window.nonplanar_mode.count()):
            if "5-Axis Non-planar" in window.nonplanar_mode.itemText(i):
                window.nonplanar_mode.setCurrentIndex(i)
                break

        def test_single_layer_render():
            try:
                print("Starting slicing...")
                window.start_slicing()

                def analyze_rendering():
                    try:
                        if not hasattr(window, 'current_layers') or not window.current_layers:
                            print("ERROR: No layers found")
                            app.quit()
                            return

                        print(f"Found {len(window.current_layers)} layers")

                        # Test rendering a specific layer (layer 10)
                        test_layer_idx = min(10, len(window.current_layers) - 1)
                        layer_data = window.current_layers[test_layer_idx]

                        print(f"\n=== Testing Layer {test_layer_idx} ===")
                        print(f"Layer data keys: {list(layer_data.keys())}")
                        print(f"Z-height: {layer_data.get('z_height')}")
                        print(f"Mode: {layer_data.get('mode')}")

                        if 'polygons' in layer_data:
                            polygons = layer_data['polygons']
                            print(f"Number of polygons: {len(polygons)}")

                            # Test what happens when we manually render just the polygons
                            print("\n=== Manual Polygon Analysis ===")
                            for i, polygon in enumerate(polygons[:3]):
                                print(f"Polygon {i}:")

                                if hasattr(polygon, 'exterior'):
                                    coords = list(polygon.exterior.coords)
                                    print(f"  Coords count: {len(coords)}")

                                    if len(coords) > 0:
                                        x_coords = [coord[0] for coord in coords]
                                        y_coords = [coord[1] for coord in coords]
                                        print(f"  X range: {min(x_coords):.2f} to {max(x_coords):.2f}")
                                        print(f"  Y range: {min(y_coords):.2f} to {max(y_coords):.2f}")

                                        # This is exactly what the render method should do
                                        z_height = layer_data.get('z_height', 0)
                                        z_coords = [z_height] * len(coords)

                                        print(f"  Z-height used: {z_height}")
                                        print(f"  Total points to plot: {len(x_coords)}")

                                        # Check if coordinates look reasonable
                                        mesh_bounds = mesh.bounds
                                        mesh_x_range = mesh_bounds[1][0] - mesh_bounds[0][0]
                                        mesh_y_range = mesh_bounds[1][1] - mesh_bounds[0][1]

                                        polygon_x_range = max(x_coords) - min(x_coords)
                                        polygon_y_range = max(y_coords) - min(y_coords)

                                        print(f"  Mesh bounds: X={mesh_bounds[0][0]:.1f} to {mesh_bounds[1][0]:.1f}, Y={mesh_bounds[0][1]:.1f} to {mesh_bounds[1][1]:.1f}")
                                        print(f"  Polygon size: {polygon_x_range:.1f} x {polygon_y_range:.1f}")
                                        print(f"  Mesh size: {mesh_x_range:.1f} x {mesh_y_range:.1f}")

                                        if (polygon_x_range > mesh_x_range * 5 or polygon_y_range > mesh_y_range * 5):
                                            print(f"  PROBLEM: Polygon is way too large!")
                                        elif (polygon_x_range < mesh_x_range * 0.1 and polygon_y_range < mesh_y_range * 0.1):
                                            print(f"  PROBLEM: Polygon is too small!")
                                        else:
                                            print(f"  OK: Polygon size looks reasonable")

                                        # Check specific coordinates
                                        if len(coords) >= 2:
                                            print(f"  First few coords: {coords[:3]}")
                                            print(f"  Last few coords: {coords[-3:]}")

                        print("\n=== Rendering Test Complete ===")

                    except Exception as e:
                        print(f"ERROR in analysis: {e}")
                        import traceback
                        traceback.print_exc()

                    app.quit()

                QTimer.singleShot(8000, analyze_rendering)  # Wait for slicing

            except Exception as e:
                print(f"ERROR starting test: {e}")
                app.quit()

        QTimer.singleShot(1000, test_single_layer_render)
        QTimer.singleShot(20000, app.quit)  # Timeout

        app.exec()

    except Exception as e:
        print(f"ERROR: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    debug_rendering()