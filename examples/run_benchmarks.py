#!/usr/bin/env python3
"""
Performance Benchmarks for Advanced 5-Axis Python Slicer
========================================================

Runs comprehensive performance benchmarks and displays results.
"""

import sys
import os
import time
from pathlib import Path

# Add src directory to Python path
src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))

def run_benchmarks():
    """Run comprehensive performance benchmarks."""
    print("=" * 60)
    print("Advanced 5-Axis Python Slicer - Performance Benchmarks")
    print("=" * 60)

    benchmarks = []

    # Test 1: Import Performance
    print("\n1. Testing Import Performance...")
    start_time = time.time()
    try:
        import trimesh
        import numpy as np
        from gui.comprehensive_slicer import ComprehensiveSlicerGUI
        from engines.high_performance_slicer_no_numba import HighPerformanceSlicingEngine
        import_time = time.time() - start_time
        print(f"✅ All modules imported in {import_time:.3f} seconds")
        benchmarks.append(("Module Import", import_time, "seconds"))
    except Exception as e:
        print(f"❌ Import failed: {e}")
        benchmarks.append(("Module Import", 0, "FAILED"))

    # Test 2: Mesh Creation Performance
    print("\n2. Testing Mesh Creation Performance...")
    try:
        start_time = time.time()
        simple_mesh = trimesh.creation.box([10, 10, 10])
        complex_mesh = trimesh.creation.icosphere(subdivisions=3)
        cylinder_mesh = trimesh.creation.cylinder(radius=5, height=20, sections=32)
        creation_time = time.time() - start_time

        print(f"   Simple cube: {len(simple_mesh.vertices)} vertices")
        print(f"   Complex sphere: {len(complex_mesh.vertices)} vertices")
        print(f"   Detailed cylinder: {len(cylinder_mesh.vertices)} vertices")
        print(f"✅ Mesh creation completed in {creation_time:.3f} seconds")
        benchmarks.append(("Mesh Creation", creation_time, "seconds"))
    except Exception as e:
        print(f"❌ Mesh creation failed: {e}")
        benchmarks.append(("Mesh Creation", 0, "FAILED"))

    # Test 3: Array Operations Performance
    print("\n3. Testing NumPy Array Operations...")
    try:
        start_time = time.time()

        # Large array operations
        large_array = np.random.rand(100000, 3)
        transformed = np.dot(large_array, np.random.rand(3, 3))
        normalized = transformed / np.linalg.norm(transformed, axis=1, keepdims=True)

        array_time = time.time() - start_time
        print(f"✅ Array operations on 100k points completed in {array_time:.3f} seconds")
        benchmarks.append(("Array Operations", array_time, "seconds"))
    except Exception as e:
        print(f"❌ Array operations failed: {e}")
        benchmarks.append(("Array Operations", 0, "FAILED"))

    # Test 4: Multi-threading Capability
    print("\n4. Testing Multi-threading Capability...")
    try:
        import concurrent.futures
        import threading

        start_time = time.time()

        def cpu_intensive_task(n):
            result = 0
            for i in range(n):
                result += i ** 2
            return result

        # Single-threaded
        single_start = time.time()
        results_single = [cpu_intensive_task(50000) for _ in range(4)]
        single_time = time.time() - single_start

        # Multi-threaded
        multi_start = time.time()
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
            futures = [executor.submit(cpu_intensive_task, 50000) for _ in range(4)]
            results_multi = [future.result() for future in futures]
        multi_time = time.time() - multi_start

        speedup = single_time / multi_time if multi_time > 0 else 0
        print(f"   Single-threaded: {single_time:.3f} seconds")
        print(f"   Multi-threaded:  {multi_time:.3f} seconds")
        print(f"   Speedup: {speedup:.2f}x")
        print(f"✅ Multi-threading test completed")
        benchmarks.append(("Single-threaded", single_time, "seconds"))
        benchmarks.append(("Multi-threaded", multi_time, "seconds"))
        benchmarks.append(("Threading Speedup", speedup, "x"))

    except Exception as e:
        print(f"❌ Multi-threading test failed: {e}")
        benchmarks.append(("Multi-threading", 0, "FAILED"))

    # Test 5: Memory Usage Estimation
    print("\n5. Testing Memory Usage...")
    try:
        import psutil
        import gc

        process = psutil.Process(os.getpid())
        initial_memory = process.memory_info().rss / 1024 / 1024  # MB

        # Create large data structures
        large_meshes = []
        for i in range(10):
            mesh = trimesh.creation.icosphere(subdivisions=4)
            large_meshes.append(mesh)

        peak_memory = process.memory_info().rss / 1024 / 1024  # MB
        memory_used = peak_memory - initial_memory

        # Cleanup
        del large_meshes
        gc.collect()

        final_memory = process.memory_info().rss / 1024 / 1024  # MB

        print(f"   Initial memory: {initial_memory:.1f} MB")
        print(f"   Peak memory: {peak_memory:.1f} MB")
        print(f"   Memory used: {memory_used:.1f} MB")
        print(f"   Final memory: {final_memory:.1f} MB")
        print(f"✅ Memory test completed")
        benchmarks.append(("Memory Usage", memory_used, "MB"))

    except ImportError:
        print("   psutil not available, skipping memory test")
        benchmarks.append(("Memory Usage", 0, "SKIPPED"))
    except Exception as e:
        print(f"❌ Memory test failed: {e}")
        benchmarks.append(("Memory Usage", 0, "FAILED"))

    # Test 6: File I/O Performance
    print("\n6. Testing File I/O Performance...")
    try:
        test_dir = Path(__file__).parent.parent / "tests"
        test_files = list(test_dir.glob("*.stl"))

        if test_files:
            start_time = time.time()
            for test_file in test_files[:3]:  # Test up to 3 files
                mesh = trimesh.load(str(test_file))
                print(f"   Loaded {test_file.name}: {len(mesh.vertices)} vertices")
            io_time = time.time() - start_time
            print(f"✅ File I/O test completed in {io_time:.3f} seconds")
            benchmarks.append(("File I/O", io_time, "seconds"))
        else:
            print("   No test files found, creating test file...")
            test_mesh = trimesh.creation.box([20, 20, 20])
            test_file = test_dir / "benchmark_test.stl"

            # Test write
            start_time = time.time()
            test_mesh.export(str(test_file))
            write_time = time.time() - start_time

            # Test read
            start_time = time.time()
            loaded_mesh = trimesh.load(str(test_file))
            read_time = time.time() - start_time

            print(f"   Write time: {write_time:.3f} seconds")
            print(f"   Read time: {read_time:.3f} seconds")
            print(f"✅ File I/O test completed")
            benchmarks.append(("File Write", write_time, "seconds"))
            benchmarks.append(("File Read", read_time, "seconds"))

    except Exception as e:
        print(f"❌ File I/O test failed: {e}")
        benchmarks.append(("File I/O", 0, "FAILED"))

    # Print summary
    print("\n" + "=" * 60)
    print("BENCHMARK SUMMARY")
    print("=" * 60)

    for test_name, result, unit in benchmarks:
        if unit == "FAILED" or unit == "SKIPPED":
            status = "❌" if unit == "FAILED" else "⏭️"
            print(f"{status} {test_name}: {unit}")
        else:
            print(f"✅ {test_name}: {result:.3f} {unit}")

    # Performance recommendations
    print("\n" + "=" * 60)
    print("PERFORMANCE RECOMMENDATIONS")
    print("=" * 60)

    # Check if numpy/trimesh operations are fast enough
    array_result = next((r for n, r, u in benchmarks if n == "Array Operations" and u != "FAILED"), None)
    if array_result and array_result < 0.1:
        print("✅ Array operations are fast - good NumPy performance")
    elif array_result:
        print("⚠️  Array operations are slow - consider upgrading NumPy or CPU")

    # Check threading efficiency
    speedup = next((r for n, r, u in benchmarks if n == "Threading Speedup" and u != "FAILED"), None)
    if speedup and speedup > 2.0:
        print("✅ Multi-threading shows good speedup - enable multi-threading")
    elif speedup and speedup > 1.2:
        print("⚠️  Multi-threading shows modest speedup - threading may help for complex models")
    elif speedup:
        print("❌ Multi-threading shows poor speedup - stick to single-threaded mode")

    # Memory recommendations
    memory_used = next((r for n, r, u in benchmarks if n == "Memory Usage" and u != "FAILED"), None)
    if memory_used and memory_used < 100:
        print("✅ Memory usage is efficient - can handle large models")
    elif memory_used and memory_used < 500:
        print("⚠️  Moderate memory usage - watch memory with very large models")
    elif memory_used:
        print("❌ High memory usage - be careful with large/complex models")

    print("\nBenchmark complete! Use these results to optimize your slicing settings.")
    return True

if __name__ == "__main__":
    success = run_benchmarks()
    sys.exit(0 if success else 1)