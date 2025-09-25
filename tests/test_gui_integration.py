#!/usr/bin/env python3
"""
Test script for GUI integration with non-planar functionality
"""

import sys
from pathlib import Path

def test_gui_imports():
    """Test that GUI can import all required modules"""
    print("Testing GUI imports...")

    try:
        # Test basic imports
        from config import SlicerConfig
        print("✓ SlicerConfig import successful")

        from slicer_core import SlicerCore
        print("✓ SlicerCore import successful")

        from nonplanar_slicer import NonPlanarSlicer
        print("✓ NonPlanarSlicer import successful")

        from advanced_slicer_gui import AdvancedSlicerGUI
        print("✓ AdvancedSlicerGUI import successful")

        return True

    except Exception as e:
        print(f"✗ Import failed: {e}")
        return False

def test_config_integration():
    """Test configuration with non-planar settings"""
    print("\nTesting configuration integration...")

    try:
        config = SlicerConfig()

        # Test new non-planar settings
        config.nonplanar_mode = "3axis_nonplanar"
        config.max_slope_3axis = 35.0
        config.nonplanar_grid_size = 150

        # Validate
        result = config.validate()

        if result:
            print("✓ Configuration validation successful")
            print(f"  - Non-planar mode: {config.nonplanar_mode}")
            print(f"  - Max slope: {config.max_slope_3axis}°")
            print(f"  - Grid size: {config.nonplanar_grid_size}")
            return True
        else:
            print("✗ Configuration validation failed")
            return False

    except Exception as e:
        print(f"✗ Configuration test failed: {e}")
        return False

def test_slicer_integration():
    """Test slicer with non-planar mode"""
    print("\nTesting slicer integration...")

    try:
        config = SlicerConfig()
        config.nonplanar_mode = "3axis_nonplanar"
        config.slicing_mode = "3axis"

        slicer = SlicerCore(config)
        print("✓ SlicerCore created with non-planar config")

        # Check that nonplanar_slicer is available
        if hasattr(slicer, 'nonplanar_slicer'):
            print("✓ Non-planar slicer component available")
            return True
        else:
            print("✗ Non-planar slicer component missing")
            return False

    except Exception as e:
        print(f"✗ Slicer integration test failed: {e}")
        return False

def test_gui_components():
    """Test GUI component creation without opening window"""
    print("\nTesting GUI component creation...")

    try:
        import tkinter as tk

        # Create root but don't show it
        root = tk.Tk()
        root.withdraw()  # Hide the window

        # Test that we can create the GUI object
        gui = AdvancedSlicerGUI(root)

        # Check that non-planar variables exist
        required_vars = [
            'nonplanar_mode',
            'max_slope_3axis',
            'nonplanar_grid_size'
        ]

        missing_vars = []
        for var_name in required_vars:
            if not hasattr(gui, var_name):
                missing_vars.append(var_name)

        if missing_vars:
            print(f"✗ Missing GUI variables: {missing_vars}")
            return False
        else:
            print("✓ All required GUI variables present")
            print(f"  - Non-planar mode: {gui.nonplanar_mode.get()}")
            print(f"  - Max slope: {gui.max_slope_3axis.get()}")
            print(f"  - Grid size: {gui.nonplanar_grid_size.get()}")

        # Test configuration update
        gui.update_config_from_gui()
        print("✓ Configuration update from GUI successful")

        # Cleanup
        root.destroy()
        return True

    except Exception as e:
        print(f"✗ GUI component test failed: {e}")
        return False

def test_command_line_integration():
    """Test command line integration"""
    print("\nTesting command line integration...")

    try:
        # Test that main.py accepts new arguments
        import subprocess
        import sys

        # Run main.py with help to see if new arguments are present
        result = subprocess.run(
            [sys.executable, "main.py", "--help"],
            capture_output=True,
            text=True,
            timeout=10
        )

        help_output = result.stdout

        # Check for new arguments
        required_args = ["--nonplanar", "--max-slope"]
        missing_args = []

        for arg in required_args:
            if arg not in help_output:
                missing_args.append(arg)

        if missing_args:
            print(f"✗ Missing command line arguments: {missing_args}")
            return False
        else:
            print("✓ All required command line arguments present")
            return True

    except Exception as e:
        print(f"✗ Command line integration test failed: {e}")
        return False

def main():
    """Run all integration tests"""
    print("Non-planar GUI Integration Test")
    print("=" * 40)

    tests = [
        test_gui_imports,
        test_config_integration,
        test_slicer_integration,
        test_gui_components,
        test_command_line_integration
    ]

    passed = 0
    total = len(tests)

    for test in tests:
        try:
            if test():
                passed += 1
        except Exception as e:
            print(f"✗ Test failed with exception: {e}")

    print(f"\nResults: {passed}/{total} tests passed")

    if passed == total:
        print("🎉 All integration tests passed!")
        print("\nYou can now use:")
        print("- python run_advanced_gui.bat")
        print("- Select non-planar modes in the Slicing tab")
        print("- Access G-code bending in Advanced tab")
    else:
        print("❌ Some tests failed - check the output above")

    return passed == total

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)