#!/usr/bin/env python3
"""
Simple test script for GUI integration with non-planar functionality
"""

import sys
from pathlib import Path

def test_gui_imports():
    """Test that GUI can import all required modules"""
    print("Testing GUI imports...")

    try:
        # Test basic imports
        from config import SlicerConfig
        print("OK - SlicerConfig import successful")

        from slicer_core import SlicerCore
        print("OK - SlicerCore import successful")

        from nonplanar_slicer import NonPlanarSlicer
        print("OK - NonPlanarSlicer import successful")

        from advanced_slicer_gui import AdvancedSlicerGUI
        print("OK - AdvancedSlicerGUI import successful")

        return True

    except Exception as e:
        print(f"FAIL - Import failed: {e}")
        return False

def test_config_integration():
    """Test configuration with non-planar settings"""
    print("\nTesting configuration integration...")

    try:
        from config import SlicerConfig
        config = SlicerConfig()

        # Test new non-planar settings
        config.nonplanar_mode = "3axis_nonplanar"
        config.max_slope_3axis = 35.0

        # Validate
        result = config.validate()

        if result:
            print("OK - Configuration validation successful")
            print(f"  Non-planar mode: {config.nonplanar_mode}")
            print(f"  Max slope: {config.max_slope_3axis} degrees")
            return True
        else:
            print("FAIL - Configuration validation failed")
            return False

    except Exception as e:
        print(f"FAIL - Configuration test failed: {e}")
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
        if "--nonplanar" in help_output and "--max-slope" in help_output:
            print("OK - Command line arguments present")
            return True
        else:
            print("FAIL - Missing command line arguments")
            return False

    except Exception as e:
        print(f"FAIL - Command line integration test failed: {e}")
        return False

def main():
    """Run all integration tests"""
    print("Non-planar GUI Integration Test")
    print("=" * 40)

    tests = [
        test_gui_imports,
        test_config_integration,
        test_command_line_integration
    ]

    passed = 0
    total = len(tests)

    for test in tests:
        try:
            if test():
                passed += 1
        except Exception as e:
            print(f"FAIL - Test failed with exception: {e}")

    print(f"\nResults: {passed}/{total} tests passed")

    if passed == total:
        print("\nSUCCESS - All integration tests passed!")
        print("\nYou can now use:")
        print("- python run_advanced_gui.bat")
        print("- Select non-planar modes in the Slicing tab")
        print("- Access G-code bending in Advanced tab")
    else:
        print("FAIL - Some tests failed")

    return passed == total

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)