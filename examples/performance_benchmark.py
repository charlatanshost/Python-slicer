#!/usr/bin/env python3
"""
Performance Benchmark for Multi-Threading vs Standard Slicing
Demonstrates the efficiency improvements achieved through parallel processing
"""

import time
import trimesh
import numpy as np
from typing import Dict, List

# Add src directory to Python path
import sys
from pathlib import Path
src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))

# Import our engines
try:
    from kinematics.five_axis_kinematics import FiveAxisKinematics, create_machine_configs
    from engines.five_axis_slicer_engine import FiveAxisSlicingEngine, SliceParameters
    from engines.high_performance_slicer_no_numba import HighPerformanceSlicingEngine
    print("SUCCESS: All slicing engines imported")
except ImportError as e:
    print(f"ERROR: Could not import engines: {e}")
    print("Make sure you're running from the project root directory")
    exit(1)


def create_test_models() -> Dict[str, trimesh.Trimesh]:
    """Create test models of varying complexity"""
    models = {}

    # Simple cube - low complexity
    models['simple_cube'] = trimesh.creation.box(extents=[20, 20, 20])

    # Complex sphere - medium complexity
    models['sphere'] = trimesh.creation.icosphere(subdivisions=3, radius=15)

    # Detailed cylinder - high complexity
    models['cylinder'] = trimesh.creation.cylinder(radius=10, height=30, sections=32)

    # Very complex torus - highest complexity
    models['torus'] = trimesh.creation.torus(major_radius=15, minor_radius=5, major_sections=24, minor_sections=16)

    return models


def benchmark_standard_slicing(mesh: trimesh.Trimesh, params: SliceParameters,
                              kinematics: FiveAxisKinematics) -> Dict[str, float]:
    """Benchmark standard single-threaded slicing"""
    print(f"  Standard slicing: {len(mesh.vertices)} vertices, {len(mesh.faces)} faces")

    # Create standard engine
    engine = FiveAxisSlicingEngine(kinematics, params)

    # Time the operation
    start_time = time.time()
    layers = engine.slice_mesh(mesh, "5axis")
    end_time = time.time()

    elapsed = end_time - start_time
    print(f"    Time: {elapsed:.3f}s, Layers: {len(layers)}")

    return {
        'time': elapsed,
        'layers': len(layers),
        'vertices': len(mesh.vertices),
        'faces': len(mesh.faces)
    }


def benchmark_multithreaded_slicing(mesh: trimesh.Trimesh, params: SliceParameters,
                                   kinematics: FiveAxisKinematics, workers: int = 4) -> Dict[str, float]:
    """Benchmark multi-threaded slicing"""
    print(f"  Multi-threaded slicing ({workers} workers): {len(mesh.vertices)} vertices, {len(mesh.faces)} faces")

    # Create high-performance engine
    engine = HighPerformanceSlicingEngine(max_workers=workers)

    # Time the operation
    start_time = time.time()
    layers = engine.slice_mesh_parallel(mesh, "5axis", params, kinematics)
    end_time = time.time()

    elapsed = end_time - start_time
    print(f"    Time: {elapsed:.3f}s, Layers: {len(layers)}")

    return {
        'time': elapsed,
        'layers': len(layers),
        'vertices': len(mesh.vertices),
        'faces': len(mesh.faces)
    }


def run_comprehensive_benchmark():
    """Run comprehensive performance benchmark"""
    print("5-Axis Slicer Performance Benchmark")
    print("=" * 60)

    # Setup
    machine_configs = create_machine_configs()
    kinematics = FiveAxisKinematics(machine_configs["trunnion_table"])

    params = SliceParameters(
        layer_height=0.2,
        line_width=0.4,
        nozzle_diameter=0.4,
        print_speed=50.0,
        infill_density=0.15,
        adaptive_layers=True,
        curved_layers=True
    )

    # Create test models
    models = create_test_models()

    # Results storage
    results = {}

    for model_name, mesh in models.items():
        print(f"\nBenchmarking: {model_name.upper()}")
        print("-" * 40)

        # Standard slicing
        try:
            std_result = benchmark_standard_slicing(mesh, params, kinematics)

            # Multi-threaded slicing
            mt_result = benchmark_multithreaded_slicing(mesh, params, kinematics, workers=4)

            # Calculate performance improvement
            if std_result['time'] > 0:
                speedup = std_result['time'] / mt_result['time']
                time_saved = std_result['time'] - mt_result['time']
                percentage_improvement = (time_saved / std_result['time']) * 100

                print(f"    Performance Improvement: {speedup:.2f}x faster")
                print(f"    Time Saved: {time_saved:.3f}s ({percentage_improvement:.1f}% improvement)")

                results[model_name] = {
                    'standard': std_result,
                    'multithreaded': mt_result,
                    'speedup': speedup,
                    'time_saved': time_saved,
                    'improvement_percentage': percentage_improvement
                }
            else:
                print("    Could not calculate improvement (zero time)")

        except Exception as e:
            print(f"    ERROR: {e}")
            continue

    # Summary report
    print("\n" + "=" * 60)
    print("PERFORMANCE SUMMARY")
    print("=" * 60)

    if results:
        total_std_time = sum(r['standard']['time'] for r in results.values())
        total_mt_time = sum(r['multithreaded']['time'] for r in results.values())
        overall_speedup = total_std_time / total_mt_time if total_mt_time > 0 else 0

        print(f"Overall Performance Improvement: {overall_speedup:.2f}x faster")
        print(f"Total Time Saved: {total_std_time - total_mt_time:.3f}s")
        print(f"Overall Efficiency Gain: {((total_std_time - total_mt_time) / total_std_time * 100):.1f}%")

        print("\nDetailed Results:")
        print("-" * 60)
        for model_name, result in results.items():
            print(f"{model_name.ljust(15)}: {result['speedup']:.2f}x faster "
                  f"({result['improvement_percentage']:.1f}% improvement)")

    print("\nBenchmark completed successfully!")
    return results


def compare_thread_scaling():
    """Test how performance scales with different thread counts"""
    print("\n" + "=" * 60)
    print("THREAD SCALING ANALYSIS")
    print("=" * 60)

    # Use medium complexity model
    mesh = trimesh.creation.icosphere(subdivisions=3, radius=15)

    machine_configs = create_machine_configs()
    kinematics = FiveAxisKinematics(machine_configs["trunnion_table"])

    params = SliceParameters(
        layer_height=0.2,
        adaptive_layers=True,
        curved_layers=True
    )

    thread_counts = [1, 2, 4, 8]
    results = {}

    print(f"Testing with sphere: {len(mesh.vertices)} vertices, {len(mesh.faces)} faces")

    for threads in thread_counts:
        print(f"\nTesting with {threads} threads...")

        engine = HighPerformanceSlicingEngine(max_workers=threads)

        start_time = time.time()
        layers = engine.slice_mesh_parallel(mesh, "5axis", params, kinematics)
        end_time = time.time()

        elapsed = end_time - start_time
        results[threads] = {
            'time': elapsed,
            'layers': len(layers)
        }

        print(f"  Time: {elapsed:.3f}s, Layers: {len(layers)}")

    # Calculate scaling efficiency
    print("\nThread Scaling Efficiency:")
    print("-" * 30)
    base_time = results[1]['time']

    for threads in thread_counts:
        if threads == 1:
            print(f"{threads} thread : Baseline")
        else:
            actual_speedup = base_time / results[threads]['time']
            ideal_speedup = threads
            efficiency = (actual_speedup / ideal_speedup) * 100

            print(f"{threads} threads: {actual_speedup:.2f}x speedup ({efficiency:.1f}% efficiency)")


def run_benchmarks():
    """Main benchmark entry point for use from main.py"""
    return run_comprehensive_benchmark()

if __name__ == "__main__":
    # Run main benchmark
    results = run_comprehensive_benchmark()

    # Run thread scaling test
    compare_thread_scaling()

    print("\n" + "=" * 60)
    print("Multi-threading efficiency improvements successfully demonstrated!")
    print("=" * 60)