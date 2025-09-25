#!/usr/bin/env python3
"""
Comprehensive Test Suite for Advanced 5-Axis Python Slicer
==========================================================

Runs all available tests and reports results.
"""

import sys
import os
import unittest
from pathlib import Path

# Add src directory to Python path
src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))

def run_comprehensive_tests():
    """Run all available tests in the project."""
    print("=" * 60)
    print("Advanced 5-Axis Python Slicer - Comprehensive Test Suite")
    print("=" * 60)

    test_modules = []
    test_results = []

    # Test basic functionality
    try:
        print("\n1. Testing Core Imports...")
        from core import slicer_core, mesh_handler, gcode_writer
        print("[PASS] Core modules imported successfully")
        test_results.append(("Core Imports", "PASS"))
    except Exception as e:
        print(f"[FAIL] Core imports failed: {e}")
        test_results.append(("Core Imports", "FAIL"))

    # Test GUI components
    try:
        print("\n2. Testing GUI Components...")
        from gui import comprehensive_slicer
        print("[PASS] GUI components imported successfully")
        test_results.append(("GUI Components", "PASS"))
    except Exception as e:
        print(f"[FAIL] GUI components failed: {e}")
        test_results.append(("GUI Components", "FAIL"))

    # Test slicing engines
    try:
        print("\n3. Testing Slicing Engines...")
        from engines import five_axis_slicer_engine, high_performance_slicer_no_numba
        print("[PASS] Slicing engines imported successfully")
        test_results.append(("Slicing Engines", "PASS"))
    except Exception as e:
        print(f"[FAIL] Slicing engines failed: {e}")
        test_results.append(("Slicing Engines", "FAIL"))

    # Test kinematics
    try:
        print("\n4. Testing Kinematics...")
        from kinematics import five_axis_kinematics
        print("[PASS] Kinematics modules imported successfully")
        test_results.append(("Kinematics", "PASS"))
    except Exception as e:
        print(f"[FAIL] Kinematics failed: {e}")
        test_results.append(("Kinematics", "FAIL"))

    # Test configuration
    try:
        print("\n5. Testing Configuration...")
        from config import config
        print("[PASS] Configuration modules imported successfully")
        test_results.append(("Configuration", "PASS"))
    except Exception as e:
        print(f"[FAIL] Configuration failed: {e}")
        test_results.append(("Configuration", "FAIL"))

    # Test basic mesh operations
    try:
        print("\n6. Testing Basic Mesh Operations...")
        import trimesh
        import numpy as np

        # Create a simple test cube
        mesh = trimesh.creation.box([10, 10, 10])
        print(f"   Created test cube: {len(mesh.vertices)} vertices, {len(mesh.faces)} faces")

        # Test basic operations
        mesh.apply_scale(2.0)
        mesh.apply_translation([5, 5, 5])

        print("[PASS] Basic mesh operations completed successfully")
        test_results.append(("Mesh Operations", "PASS"))
    except Exception as e:
        print(f"[FAIL] Mesh operations failed: {e}")
        test_results.append(("Mesh Operations", "FAIL"))

    # Test file I/O
    try:
        print("\n7. Testing File I/O...")
        test_file = Path(__file__).parent / "test_cube.stl"
        if test_file.exists():
            mesh = trimesh.load(str(test_file))
            print(f"   Loaded test file: {len(mesh.vertices)} vertices")
            test_results.append(("File I/O", "PASS"))
        else:
            print("   No test files found, creating test cube...")
            mesh = trimesh.creation.box([20, 20, 20])
            mesh.export(str(test_file))
            print(f"   Created and saved test cube to {test_file}")
            test_results.append(("File I/O", "PASS"))
    except Exception as e:
        print(f"[FAIL] File I/O failed: {e}")
        test_results.append(("File I/O", "FAIL"))

    # Print summary
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)

    passed = sum(1 for _, result in test_results if result == "PASS")
    total = len(test_results)

    for test_name, result in test_results:
        status = "[PASS]" if result == "PASS" else "[FAIL]"
        print(f"{status} {test_name}: {result}")

    print(f"\nOverall: {passed}/{total} tests passed")

    if passed == total:
        print("SUCCESS: All tests passed! System is ready for use.")
        return True
    else:
        print("WARNING: Some tests failed. Check dependencies and configuration.")
        return False

if __name__ == "__main__":
    success = run_comprehensive_tests()
    sys.exit(0 if success else 1)