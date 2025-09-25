#!/usr/bin/env python3
"""
High-Performance 5-Axis Slicing Engine - No Numba Version
Optimized for multi-threading without external JIT dependencies
"""

import numpy as np
import time
from typing import List, Optional, Dict, Any, Tuple
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor, as_completed
from dataclasses import dataclass
import threading
import queue
import multiprocessing as mp

# Import our existing modules
try:
    from five_axis_slicer_engine import SliceParameters, Layer, Toolpath
    from five_axis_kinematics import FiveAxisKinematics
except ImportError:
    # Fallback definitions
    @dataclass
    class SliceParameters:
        layer_height: float = 0.2
        line_width: float = 0.4
        nozzle_diameter: float = 0.4
        print_speed: float = 50.0
        travel_speed: float = 120.0
        infill_density: float = 0.2
        infill_pattern: str = "grid"
        perimeter_count: int = 2
        adaptive_layers: bool = False
        curved_layers: bool = False
        collision_avoidance: bool = True

    @dataclass
    class Toolpath:
        points: List[List[float]]
        feed_rate: float = 50.0
        tool_orientation: Optional[List[float]] = None

    @dataclass
    class Layer:
        z_height: float
        contours: List[Toolpath]
        infill_paths: List[Toolpath]
        supports: List[Toolpath]


class PerformanceOptimizer:
    """Performance monitoring and optimization utilities"""

    def __init__(self):
        self.metrics = {
            'slice_times': [],
            'memory_usage': [],
            'thread_utilization': []
        }
        self._cache = {}
        self._cache_lock = threading.Lock()

    def time_operation(self, operation_name: str):
        """Context manager for timing operations"""
        return OperationTimer(operation_name, self)

    def cache_result(self, key: str, result: Any):
        """Thread-safe cache storage"""
        with self._cache_lock:
            self._cache[key] = result

    def get_cached_result(self, key: str) -> Optional[Any]:
        """Thread-safe cache retrieval"""
        with self._cache_lock:
            return self._cache.get(key)

    def clear_cache(self):
        """Clear performance cache"""
        with self._cache_lock:
            self._cache.clear()

    def get_performance_report(self) -> Dict[str, Any]:
        """Generate performance summary"""
        return {
            'total_operations': len(self.metrics['slice_times']),
            'avg_slice_time': np.mean(self.metrics['slice_times']) if self.metrics['slice_times'] else 0,
            'cache_hits': len(self._cache),
        }


class OperationTimer:
    """Context manager for timing operations"""

    def __init__(self, name: str, optimizer: PerformanceOptimizer):
        self.name = name
        self.optimizer = optimizer
        self.start_time = None

    def __enter__(self):
        self.start_time = time.time()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.start_time:
            elapsed = time.time() - self.start_time
            self.optimizer.metrics['slice_times'].append(elapsed)


class HighPerformanceSlicingEngine:
    """High-performance multi-threaded slicing engine without numba dependency"""

    def __init__(self, max_workers: Optional[int] = None):
        self.max_workers = max_workers or min(mp.cpu_count(), 8)
        self.optimizer = PerformanceOptimizer()
        self._memory_pool = queue.Queue()
        self._setup_memory_pool()

    def _setup_memory_pool(self):
        """Pre-allocate memory buffers for improved performance"""
        for _ in range(self.max_workers * 2):
            # Pre-allocate common array sizes
            buffer = {
                'points': np.zeros((1000, 3)),
                'normals': np.zeros((1000, 3)),
                'indices': np.zeros(1000, dtype=int)
            }
            self._memory_pool.put(buffer)

    def _get_memory_buffer(self):
        """Get a pre-allocated memory buffer"""
        try:
            return self._memory_pool.get_nowait()
        except queue.Empty:
            # Create new buffer if pool is empty
            return {
                'points': np.zeros((1000, 3)),
                'normals': np.zeros((1000, 3)),
                'indices': np.zeros(1000, dtype=int)
            }

    def _return_memory_buffer(self, buffer):
        """Return buffer to pool"""
        try:
            self._memory_pool.put_nowait(buffer)
        except queue.Full:
            pass  # Discard if pool is full

    def slice_mesh_parallel(self, mesh, mode: str, params: SliceParameters,
                           kinematics: Any) -> List[Layer]:
        """Multi-threaded mesh slicing"""

        with self.optimizer.time_operation(f"parallel_slice_{mode}"):
            print(f"Starting parallel {mode} slicing with {self.max_workers} workers...")

            # Calculate layer heights
            layers_info = self._calculate_layer_heights(mesh, params)
            print(f"Calculated {len(layers_info)} layer heights")

            if not layers_info:
                print("Warning: No layers calculated")
                return []

            # Slice layers in parallel
            layers = self._slice_layers_parallel(mesh, layers_info, mode, params, kinematics)

            print(f"Parallel slicing completed. Generated {len(layers)} layers")
            return layers

    def _calculate_layer_heights(self, mesh, params: SliceParameters) -> List[float]:
        """Calculate layer heights with optional adaptive sizing"""
        if not hasattr(mesh, 'bounds'):
            return []

        z_min, z_max = mesh.bounds[0][2], mesh.bounds[1][2]
        total_height = z_max - z_min

        if total_height <= 0:
            return []

        if params.adaptive_layers:
            # Adaptive layer heights based on geometry complexity
            layer_heights = []
            current_z = z_min

            while current_z < z_max:
                # Simple adaptive logic - can be enhanced
                base_height = params.layer_height

                # Add some variation for testing
                adaptive_factor = 0.8 + 0.4 * np.sin(current_z * 0.5)
                layer_height = base_height * adaptive_factor

                layer_heights.append(current_z)
                current_z += layer_height

            return layer_heights
        else:
            # Fixed layer heights
            num_layers = max(1, int(total_height / params.layer_height))
            return [z_min + (i + 0.5) * params.layer_height for i in range(num_layers)]

    def _slice_layers_parallel(self, mesh, layer_heights: List[float], mode: str,
                             params: SliceParameters, kinematics: Any) -> List[Layer]:
        """Slice multiple layers in parallel"""

        # Split layers into chunks for workers
        chunk_size = max(1, len(layer_heights) // self.max_workers)
        layer_chunks = [layer_heights[i:i + chunk_size]
                       for i in range(0, len(layer_heights), chunk_size)]

        layers = []

        # Use ThreadPoolExecutor for I/O bound operations
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            # Submit chunks to workers
            future_to_chunk = {
                executor.submit(self._slice_layer_chunk, mesh, chunk, mode, params, kinematics): chunk
                for chunk in layer_chunks
            }

            # Collect results
            for future in as_completed(future_to_chunk):
                chunk = future_to_chunk[future]
                try:
                    chunk_layers = future.result()
                    layers.extend(chunk_layers)
                except Exception as e:
                    print(f"Layer chunk processing failed: {e}")

        # Sort layers by height
        layers.sort(key=lambda x: x.z_height)
        return layers

    def _slice_layer_chunk(self, mesh, layer_heights: List[float], mode: str,
                          params: SliceParameters, kinematics: Any) -> List[Layer]:
        """Process a chunk of layers in a single thread"""
        chunk_layers = []

        # Get memory buffer for this worker
        buffer = self._get_memory_buffer()

        try:
            for z_height in layer_heights:
                layer = self._slice_single_layer(mesh, z_height, mode, params, kinematics, buffer)
                if layer:
                    chunk_layers.append(layer)

        finally:
            # Return buffer to pool
            self._return_memory_buffer(buffer)

        return chunk_layers

    def _slice_single_layer(self, mesh, z_height: float, mode: str,
                           params: SliceParameters, kinematics: Any,
                           buffer: Dict[str, np.ndarray]) -> Optional[Layer]:
        """Slice a single layer using vectorized operations"""

        # Create intersection plane
        plane_normal = np.array([0, 0, 1])
        plane_point = np.array([0, 0, z_height])

        # Find intersections using vectorized operations
        intersections = self._vectorized_plane_intersection(mesh, plane_normal, plane_point, buffer)

        if len(intersections) == 0:
            return None

        # Generate contours
        contours = self._generate_contours_vectorized(intersections, params)

        # Generate infill
        infill_paths = self._generate_infill_vectorized(intersections, params)

        return Layer(
            z_height=z_height,
            contours=contours,
            infill_paths=infill_paths,
            supports=[]  # Can be enhanced later
        )

    def _vectorized_plane_intersection(self, mesh, plane_normal: np.ndarray,
                                     plane_point: np.ndarray, buffer: Dict[str, np.ndarray]) -> List[np.ndarray]:
        """Find plane-mesh intersections using vectorized operations"""

        if not hasattr(mesh, 'vertices') or not hasattr(mesh, 'faces'):
            return []

        vertices = np.array(mesh.vertices)
        faces = np.array(mesh.faces)

        intersections = []

        # Vectorized distance calculation
        distances = np.dot(vertices - plane_point, plane_normal)

        # Find faces that intersect the plane
        for face in faces:
            face_distances = distances[face]

            # Check if face crosses the plane
            if np.min(face_distances) <= 0 <= np.max(face_distances):
                # Calculate intersection points
                intersection_points = []

                for i in range(3):
                    j = (i + 1) % 3
                    d1, d2 = face_distances[i], face_distances[j]

                    if (d1 <= 0 <= d2) or (d2 <= 0 <= d1):
                        if abs(d1 - d2) > 1e-10:  # Avoid division by zero
                            t = -d1 / (d2 - d1)
                            point = vertices[face[i]] + t * (vertices[face[j]] - vertices[face[i]])
                            intersection_points.append(point)

                if len(intersection_points) >= 2:
                    intersections.append(np.array(intersection_points))

        return intersections

    def _generate_contours_vectorized(self, intersections: List[np.ndarray],
                                    params: SliceParameters) -> List[Toolpath]:
        """Generate contour toolpaths using vectorized operations"""

        contours = []

        for intersection_set in intersections:
            if len(intersection_set) >= 2:
                # Create toolpath from intersection points
                toolpath = Toolpath(
                    points=intersection_set.tolist(),
                    feed_rate=params.print_speed
                )
                contours.append(toolpath)

        return contours

    def _generate_infill_vectorized(self, intersections: List[np.ndarray],
                                  params: SliceParameters) -> List[Toolpath]:
        """Generate infill toolpaths using vectorized operations"""

        if params.infill_density <= 0:
            return []

        infill_paths = []

        # Simple infill generation - can be enhanced
        for intersection_set in intersections:
            if len(intersection_set) >= 2:
                # Create simple infill pattern
                center = np.mean(intersection_set, axis=0)
                infill_points = [center.tolist()]  # Simplified for now

                toolpath = Toolpath(
                    points=infill_points,
                    feed_rate=params.print_speed * 0.8  # Slower for infill
                )
                infill_paths.append(toolpath)

        return infill_paths

    def benchmark_performance(self, mesh, modes: List[str], params: SliceParameters,
                            kinematics: Any) -> Dict[str, float]:
        """Benchmark slicing performance across different modes"""

        results = {}

        for mode in modes:
            print(f"Benchmarking {mode} mode...")

            start_time = time.time()
            layers = self.slice_mesh_parallel(mesh, mode, params, kinematics)
            end_time = time.time()

            results[mode] = {
                'time': end_time - start_time,
                'layers': len(layers),
                'rate': len(layers) / (end_time - start_time) if end_time > start_time else 0
            }

            print(f"{mode}: {end_time - start_time:.2f}s, {len(layers)} layers")

        return results


# Test function
def test_no_numba_performance():
    """Test the no-numba high-performance engine"""
    import trimesh

    print("Testing High-Performance Engine (No Numba)")
    print("=" * 50)

    # Create test mesh
    cube = trimesh.creation.box(extents=[20, 20, 20])
    print(f"Created test cube: {len(cube.vertices)} vertices, {len(cube.faces)} faces")

    # Create parameters
    params = SliceParameters(
        layer_height=0.2,
        infill_density=0.2,
        adaptive_layers=True
    )

    # Create engine
    engine = HighPerformanceSlicingEngine(max_workers=4)
    print(f"Initialized engine with {engine.max_workers} workers")

    # Mock kinematics (since we don't need real 5-axis for this test)
    class MockKinematics:
        pass

    kinematics = MockKinematics()

    # Test slicing
    start_time = time.time()
    layers = engine.slice_mesh_parallel(cube, "5axis", params, kinematics)
    end_time = time.time()

    print(f"Slicing completed in {end_time - start_time:.2f} seconds")
    print(f"Generated {len(layers)} layers")

    # Performance report
    report = engine.optimizer.get_performance_report()
    print(f"Performance Report: {report}")


if __name__ == "__main__":
    test_no_numba_performance()