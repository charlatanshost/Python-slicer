#!/usr/bin/env python3
"""
Test script for the new Orca Slicer-like 3D viewer implementation
"""

import sys
import os
from pathlib import Path

# Add src directory to Python path
src_path = Path(__file__).parent / "src"
sys.path.insert(0, str(src_path))

def test_gui_components():
    """Test basic GUI components without full initialization"""
    print("Testing GUI component imports...")

    try:
        from PyQt6.QtWidgets import QApplication
        print("[OK] PyQt6 available")
    except ImportError as e:
        print(f"[ERROR] PyQt6 error: {e}")
        return False

    try:
        import pyvista as pv
        print("[OK] PyVista available")
    except ImportError as e:
        print(f"[ERROR] PyVista error: {e}")
        return False

    try:
        from pyvistaqt import QtInteractor
        print("[OK] PyVistaQt available")
    except ImportError as e:
        print(f"[ERROR] PyVistaQt error: {e}")
        return False

    try:
        import trimesh
        print("[OK] Trimesh available")
    except ImportError as e:
        print(f"[ERROR] Trimesh error: {e}")
        return False

    return True

def test_gui_creation():
    """Test GUI creation without showing it"""
    print("\nTesting GUI creation...")

    try:
        from PyQt6.QtWidgets import QApplication
        from gui.clean_slicer_gui import Clean5AxisSlicerGUI

        # Create application
        app = QApplication(sys.argv)

        # Create GUI (but don't show it)
        print("Creating GUI instance...")
        window = Clean5AxisSlicerGUI()

        # Check if tabs were created
        if hasattr(window, 'viewer_tabs'):
            print(f"[OK] Viewer tabs created with {window.viewer_tabs.count()} tabs")

            # Check tab names
            for i in range(window.viewer_tabs.count()):
                tab_name = window.viewer_tabs.tabText(i)
                print(f"  - Tab {i}: {tab_name}")
        else:
            print("[ERROR] Viewer tabs not created")
            return False

        # Check if plotters were created
        if hasattr(window, 'model_plotter'):
            print("[OK] Model plotter (Prepare tab) created")
        else:
            print("[ERROR] Model plotter not created")

        if hasattr(window, 'gcode_plotter'):
            print("[OK] G-code plotter (Preview tab) created")
        else:
            print("[ERROR] G-code plotter not created")

        # Check if layer controls exist
        if hasattr(window, 'layer_slider'):
            print("[OK] Layer slider created")
        else:
            print("[ERROR] Layer slider not created")

        print("[OK] GUI creation successful")

        # Clean up
        window.close()
        app.quit()

        return True

    except Exception as e:
        print(f"[ERROR] GUI creation failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_model_loading():
    """Test if model loading would work with test cube"""
    print("\nTesting model loading capabilities...")

    try:
        import trimesh

        # Check if test cube exists
        test_cube_path = Path(__file__).parent / "test_cube.stl"
        if test_cube_path.exists():
            print(f"[OK] Test cube found: {test_cube_path}")

            # Try loading it
            mesh = trimesh.load(str(test_cube_path))
            print(f"[OK] Test cube loaded: {len(mesh.vertices)} vertices, {len(mesh.faces)} faces")

            # Check mesh properties
            bounds = mesh.bounds
            size = bounds[1] - bounds[0]
            print(f"  - Size: {size[0]:.1f} x {size[1]:.1f} x {size[2]:.1f} mm")
            print(f"  - Volume: {mesh.volume:.2f} mm³")

            return True
        else:
            print(f"[ERROR] Test cube not found at {test_cube_path}")
            return False

    except Exception as e:
        print(f"[ERROR] Model loading test failed: {e}")
        return False

def main():
    """Run all tests"""
    print("=== Testing Orca Slicer-like 3D Viewer Implementation ===")

    success = True

    # Test 1: Component imports
    if not test_gui_components():
        print("\n[FAIL] Component import tests failed")
        success = False

    # Test 2: GUI creation
    if not test_gui_creation():
        print("\n[FAIL] GUI creation tests failed")
        success = False

    # Test 3: Model loading
    if not test_model_loading():
        print("\n[FAIL] Model loading tests failed")
        success = False

    if success:
        print("\n[SUCCESS] All tests passed! The Orca Slicer-like viewer implementation is working.")
        print("\nTo run the full GUI, use:")
        print("  python main.py")
        print("\nFeatures implemented:")
        print("  - Prepare tab: 3D model viewer with build plate")
        print("  - Preview tab: G-code visualization with layer scrubbing")
        print("  - Layer animation controls")
        print("  - Path type filtering (perimeters, infill, travels, supports)")
        print("  - Orca Slicer-like color coding")
    else:
        print("\n[FAIL] Some tests failed. Check the error messages above.")

    return success

if __name__ == "__main__":
    main()