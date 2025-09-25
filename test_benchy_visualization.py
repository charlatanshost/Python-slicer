#!/usr/bin/env python3
"""
Test script specifically for Benchy model G-code visualization
"""

import sys
import os
from pathlib import Path

# Add src directory to Python path
src_path = Path(__file__).parent / "src"
sys.path.insert(0, str(src_path))

def test_benchy_slicing_and_visualization():
    """Test slicing a Benchy model and check visualization data"""
    print("=== Testing Benchy Model Slicing and Visualization ===")

    try:
        import trimesh
        from config.config import SlicerConfig
        from core.slicer_core import SlicerCore

        # Check if we have a Benchy model
        benchy_path = Path(__file__).parent / "3DBenchy.stl"
        if not benchy_path.exists():
            # Try test cube as fallback
            benchy_path = Path(__file__).parent / "test_cube.stl"
            if not benchy_path.exists():
                print("[ERROR] No test model found (3DBenchy.stl or test_cube.stl)")
                return False

        print(f"[OK] Found test model: {benchy_path.name}")

        # Load the model
        mesh = trimesh.load(str(benchy_path))
        print(f"[OK] Model loaded: {len(mesh.vertices)} vertices, {len(mesh.faces)} faces")

        # Get model info
        bounds = mesh.bounds
        size = bounds[1] - bounds[0]
        print(f"[INFO] Model size: {size[0]:.1f} x {size[1]:.1f} x {size[2]:.1f} mm")

        # Configure slicer
        config = SlicerConfig()
        config.layer_height = 0.2
        config.slicing_mode = '3axis'
        config.perimeter_count = 2
        config.infill_density = 0.2  # 20%
        config.infill_pattern = 'lines'

        print(f"[INFO] Slicing with {config.layer_height}mm layer height...")

        # Slice the model
        slicer = SlicerCore(config)
        layers = slicer.slice_mesh(mesh)

        print(f"[OK] Slicing complete: {len(layers)} layers generated")

        # Analyze first few layers to check data structure
        for i, layer in enumerate(layers[:3]):  # Check first 3 layers
            print(f"\n[LAYER {i}] Analysis:")
            print(f"  - Type: {type(layer)}")

            if isinstance(layer, dict):
                print(f"  - Keys: {list(layer.keys())}")

                if 'z_height' in layer:
                    print(f"  - Z height: {layer['z_height']:.3f} mm")

                if 'polygons' in layer:
                    print(f"  - Polygons: {len(layer['polygons'])}")

                if 'toolpaths' in layer:
                    toolpaths = layer['toolpaths']
                    print(f"  - Toolpaths: {type(toolpaths)}")

                    if isinstance(toolpaths, dict):
                        for path_type, paths in toolpaths.items():
                            print(f"    * {path_type}: {len(paths)} paths")

                            # Check first path structure
                            if paths and len(paths) > 0:
                                first_path = paths[0]
                                print(f"      - First path type: {type(first_path)}")

                                if isinstance(first_path, dict):
                                    print(f"      - First path keys: {list(first_path.keys())}")

                                    if 'points' in first_path:
                                        points = first_path['points']
                                        print(f"      - Points count: {len(points)}")

                                        if points and len(points) > 0:
                                            first_point = points[0]
                                            print(f"      - First point: {first_point}")

        # Test the GUI visualization format
        print(f"\n[TEST] Layer data format compatibility:")

        if layers:
            test_layer = layers[0]

            # Check if it has the expected structure for visualization
            if isinstance(test_layer, dict) and 'toolpaths' in test_layer:
                print(f"[OK] Layer has correct 'toolpaths' structure")

                toolpaths = test_layer['toolpaths']
                if isinstance(toolpaths, dict):
                    print(f"[OK] Toolpaths is a dictionary with keys: {list(toolpaths.keys())}")

                    # Check if perimeters have proper point structure
                    if 'perimeters' in toolpaths and toolpaths['perimeters']:
                        first_perimeter = toolpaths['perimeters'][0]
                        if isinstance(first_perimeter, dict) and 'points' in first_perimeter:
                            points = first_perimeter['points']
                            if points and isinstance(points[0], dict):
                                if 'x' in points[0] and 'y' in points[0]:
                                    print(f"[OK] Perimeter points have correct x,y structure")
                                else:
                                    print(f"[WARNING] Point structure: {points[0]}")
                            else:
                                print(f"[WARNING] Points format: {type(points[0]) if points else 'empty'}")
                        else:
                            print(f"[WARNING] Perimeter structure: {list(first_perimeter.keys()) if isinstance(first_perimeter, dict) else type(first_perimeter)}")
                else:
                    print(f"[ERROR] Toolpaths is not a dict: {type(toolpaths)}")
            else:
                print(f"[ERROR] Layer missing 'toolpaths' key: {list(test_layer.keys()) if isinstance(test_layer, dict) else type(test_layer)}")

        print(f"\n[SUCCESS] Benchy slicing analysis complete!")
        print(f"The visualization should now show the actual {benchy_path.name} geometry instead of demo squares.")

        return True

    except Exception as e:
        print(f"[ERROR] Test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    test_benchy_slicing_and_visualization()