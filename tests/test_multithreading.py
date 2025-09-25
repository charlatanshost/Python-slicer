#!/usr/bin/env python3
"""
Test script to verify multi-threading integration in comprehensive slicer
"""

import sys
import time
import trimesh
import numpy as np

# Test the import chain
try:
    from five_axis_kinematics import FiveAxisKinematics, create_machine_configs
    from five_axis_slicer_engine import FiveAxisSlicingEngine, SliceParameters
    print("SUCCESS: 5-axis engine modules imported successfully")
except ImportError as e:
    print(f"ERROR: Error importing 5-axis modules: {e}")
    sys.exit(1)

# Test high-performance engine without numba
try:
    from high_performance_slicer import HighPerformanceSlicingEngine
    print("SUCCESS: High-performance engine imported successfully")
except ImportError as e:
    print(f"WARNING: Error importing high-performance module: {e}")
    print("  This is expected if numba is not installed")

def create_test_cube():
    """Create a simple test cube mesh"""
    # Create a 20x20x20mm cube
    cube = trimesh.creation.box(extents=[20, 20, 20])
    return cube

def test_standard_slicing():
    """Test standard 5-axis slicing engine"""
    print("\n=== Testing Standard 5-Axis Slicing ===")

    # Create test mesh
    mesh = create_test_cube()
    print(f"Created test cube with {len(mesh.vertices)} vertices")

    # Initialize kinematics
    machine_configs = create_machine_configs()
    kinematics = FiveAxisKinematics(machine_configs["trunnion_table"])

    # Create slice parameters
    params = SliceParameters(
        layer_height=0.2,
        line_width=0.4,
        nozzle_diameter=0.4,
        print_speed=50.0,
        travel_speed=120.0,
        infill_density=0.2,
        adaptive_layers=True,
        curved_layers=True
    )

    # Create slicing engine
    engine = FiveAxisSlicingEngine(kinematics, params)

    # Time the slicing operation
    start_time = time.time()
    layers = engine.slice_mesh(mesh, "5axis")
    end_time = time.time()

    print(f"Standard slicing completed in {end_time - start_time:.2f} seconds")
    print(f"Generated {len(layers)} layers")

    return layers, end_time - start_time

def test_performance_comparison():
    """Compare standard vs multi-threaded performance if available"""
    print("\n=== Performance Comparison ===")

    # Test standard slicing
    layers_std, time_std = test_standard_slicing()

    # Test multi-threaded slicing if available
    try:
        from high_performance_slicer import HighPerformanceSlicingEngine

        print("\n=== Testing Multi-Threaded 5-Axis Slicing ===")

        # Create test mesh
        mesh = create_test_cube()

        # Initialize components
        machine_configs = create_machine_configs()
        kinematics = FiveAxisKinematics(machine_configs["trunnion_table"])

        params = SliceParameters(
            layer_height=0.2,
            line_width=0.4,
            nozzle_diameter=0.4,
            print_speed=50.0,
            travel_speed=120.0,
            infill_density=0.2,
            adaptive_layers=True,
            curved_layers=True
        )

        # Create high-performance engine
        hp_engine = HighPerformanceSlicingEngine()
        print(f"Using {hp_engine.max_workers} worker threads")

        # Time the multi-threaded slicing
        start_time = time.time()
        layers_mt = hp_engine.slice_mesh_parallel(mesh, "5axis", params, kinematics)
        end_time = time.time()
        time_mt = end_time - start_time

        print(f"Multi-threaded slicing completed in {time_mt:.2f} seconds")
        print(f"Generated {len(layers_mt)} layers")

        # Calculate performance improvement
        if time_std > 0:
            speedup = time_std / time_mt
            print(f"\nPerformance Improvement: {speedup:.2f}x faster")
            print(f"Time saved: {time_std - time_mt:.2f} seconds ({(1-time_mt/time_std)*100:.1f}%)")

    except ImportError:
        print("Multi-threaded engine not available (numba not installed)")
        print("Install numba with: pip install numba")

if __name__ == "__main__":
    print("5-Axis Multi-Threading Performance Test")
    print("=" * 50)

    test_performance_comparison()

    print("\n" + "=" * 50)
    print("Test completed successfully!")
    print("\nTo enable full multi-threading support:")
    print("  pip install numba")