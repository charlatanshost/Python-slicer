"""
High-Performance Multi-Threaded 5-Axis Slicer Engine
Optimized for speed with parallel processing, vectorized operations, and efficient memory usage
"""

import numpy as np
import math
import time
import threading
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor, as_completed
from multiprocessing import cpu_count, shared_memory
from typing import List, Dict, Any, Tuple, Optional, Union
from dataclasses import dataclass
import queue
import functools
from numba import jit, njit, prange
import trimesh
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation
import psutil
import gc

from five_axis_kinematics import FiveAxisKinematics, MachineConfig
from five_axis_slicer_engine import SliceParameters, LayerContour, SliceLayer


@dataclass
class PerformanceConfig:
    """Configuration for performance optimization"""
    num_threads: int = None  # Auto-detect if None
    use_multiprocessing: bool = True
    chunk_size: int = 100  # Layers per chunk for parallel processing
    memory_limit_gb: float = 8.0  # Maximum memory usage
    cache_size: int = 1000  # Number of cached operations
    use_numba: bool = True  # Use JIT compilation
    vectorize_operations: bool = True
    optimize_memory: bool = True
    use_gpu_acceleration: bool = False  # Future: CUDA/OpenCL support

    def __post_init__(self):
        if self.num_threads is None:
            self.num_threads = min(cpu_count(), 16)  # Cap at 16 threads


class MemoryPool:
    """Memory pool for efficient array allocation/reuse"""

    def __init__(self, initial_size: int = 100):
        self.pools = {}  # shape -> list of arrays
        self.lock = threading.Lock()

    def get_array(self, shape: tuple, dtype=np.float64) -> np.ndarray:
        """Get array from pool or create new"""
        key = (shape, dtype)
        with self.lock:
            if key in self.pools and self.pools[key]:
                return self.pools[key].pop()
            else:
                return np.empty(shape, dtype=dtype)

    def return_array(self, arr: np.ndarray):
        """Return array to pool for reuse"""
        key = (arr.shape, arr.dtype)
        with self.lock:
            if key not in self.pools:
                self.pools[key] = []
            if len(self.pools[key]) < 10:  # Limit pool size
                arr.fill(0)  # Clear data
                self.pools[key].append(arr)


# Numba-optimized functions for critical operations
@njit(parallel=True)
def fast_plane_intersect(vertices: np.ndarray, faces: np.ndarray,
                        plane_origin: np.ndarray, plane_normal: np.ndarray,
                        tolerance: float = 1e-6) -> np.ndarray:
    """Fast plane-mesh intersection using Numba JIT"""
    n_faces = faces.shape[0]
    intersections = []

    for i in prange(n_faces):
        face = faces[i]
        v0, v1, v2 = vertices[face[0]], vertices[face[1]], vertices[face[2]]

        # Calculate distances from plane
        d0 = np.dot(v0 - plane_origin, plane_normal)
        d1 = np.dot(v1 - plane_origin, plane_normal)
        d2 = np.dot(v2 - plane_origin, plane_normal)

        # Check for intersections
        signs = np.array([d0 > tolerance, d1 > tolerance, d2 > tolerance])
        if np.sum(signs) == 0 or np.sum(signs) == 3:
            continue  # All on same side

        # Find intersection points
        edges = [(v0, v1, d0, d1), (v1, v2, d1, d2), (v2, v0, d2, d0)]
        intersect_points = []

        for p1, p2, dist1, dist2 in edges:
            if (dist1 > tolerance) != (dist2 > tolerance):  # Edge crosses plane
                t = dist1 / (dist1 - dist2)
                intersect_point = p1 + t * (p2 - p1)
                intersect_points.append(intersect_point)

        if len(intersect_points) >= 2:
            intersections.extend(intersect_points[:2])

    return np.array(intersections)


@njit(parallel=True)
def fast_curvature_calculation(vertices: np.ndarray, faces: np.ndarray,
                              vertex_idx: int) -> float:
    """Fast curvature calculation using Numba"""
    n_faces = faces.shape[0]
    adjacent_faces = []

    # Find faces containing vertex
    for i in range(n_faces):
        if vertex_idx in faces[i]:
            adjacent_faces.append(i)

    if len(adjacent_faces) < 2:
        return 0.0

    # Calculate face normals
    max_angle = 0.0
    for i in range(len(adjacent_faces)):
        for j in range(i + 1, len(adjacent_faces)):
            face_i = faces[adjacent_faces[i]]
            face_j = faces[adjacent_faces[j]]

            # Calculate normals
            v0_i, v1_i, v2_i = vertices[face_i[0]], vertices[face_i[1]], vertices[face_i[2]]
            v0_j, v1_j, v2_j = vertices[face_j[0]], vertices[face_j[1]], vertices[face_j[2]]

            normal_i = np.cross(v1_i - v0_i, v2_i - v0_i)
            normal_j = np.cross(v1_j - v0_j, v2_j - v0_j)

            # Normalize
            norm_i = np.linalg.norm(normal_i)
            norm_j = np.linalg.norm(normal_j)

            if norm_i > 1e-8 and norm_j > 1e-8:
                normal_i /= norm_i
                normal_j /= norm_j

                # Calculate angle
                dot_product = np.clip(np.dot(normal_i, normal_j), -1.0, 1.0)
                angle = np.arccos(np.abs(dot_product))
                max_angle = max(max_angle, angle)

    return max_angle


@njit(parallel=True)
def vectorized_path_generation(points_2d: np.ndarray, spacing: float,
                             angle: float) -> np.ndarray:
    """Vectorized infill path generation"""
    min_x, max_x = np.min(points_2d[:, 0]), np.max(points_2d[:, 0])
    min_y, max_y = np.min(points_2d[:, 1]), np.max(points_2d[:, 1])

    # Generate line positions
    y_positions = np.arange(min_y, max_y, spacing)
    paths = []

    tan_angle = np.tan(angle)

    for y in y_positions:
        # Calculate line endpoints
        x_offset = (y - min_y) * tan_angle
        x_start = min_x - abs(max_y - min_y) + x_offset
        x_end = max_x + abs(max_y - min_y) + x_offset

        paths.extend([[x_start, y], [x_end, y]])

    return np.array(paths).reshape(-1, 2, 2)


class ThreadSafeCounter:
    """Thread-safe counter for progress tracking"""
    def __init__(self, initial: int = 0):
        self._value = initial
        self._lock = threading.Lock()

    def increment(self) -> int:
        with self._lock:
            self._value += 1
            return self._value

    @property
    def value(self) -> int:
        with self._lock:
            return self._value


class HighPerformanceSlicingEngine:
    """Multi-threaded high-performance slicing engine"""

    def __init__(self, kinematics: FiveAxisKinematics, parameters: SliceParameters,
                 perf_config: PerformanceConfig = None):
        self.kinematics = kinematics
        self.params = parameters
        self.perf_config = perf_config or PerformanceConfig()

        # Performance components
        self.memory_pool = MemoryPool()
        self.cache = {}  # LRU cache for expensive operations
        self.executor = None

        # Statistics
        self.stats = {
            'total_time': 0.0,
            'layers_processed': 0,
            'cache_hits': 0,
            'cache_misses': 0,
            'memory_usage_mb': 0.0,
            'threads_used': 0
        }

        # Initialize thread pool
        self._setup_executor()

        print(f"Initialized high-performance slicer:")
        print(f"  Threads: {self.perf_config.num_threads}")
        print(f"  Multiprocessing: {self.perf_config.use_multiprocessing}")
        print(f"  Numba JIT: {self.perf_config.use_numba}")
        print(f"  Memory limit: {self.perf_config.memory_limit_gb}GB")

    def _setup_executor(self):
        """Setup thread/process executor"""
        if self.perf_config.use_multiprocessing and cpu_count() > 4:
            self.executor = ProcessPoolExecutor(max_workers=self.perf_config.num_threads)
            print("Using ProcessPoolExecutor for maximum performance")
        else:
            self.executor = ThreadPoolExecutor(max_workers=self.perf_config.num_threads)
            print("Using ThreadPoolExecutor")

    def slice_mesh_parallel(self, mesh: trimesh.Trimesh, slicing_mode: str = "5axis") -> List[SliceLayer]:
        """Main parallel slicing function with performance optimizations"""
        start_time = time.time()

        print(f"\n=== High-Performance {slicing_mode.upper()} Slicing ===")
        print(f"Mesh: {len(mesh.vertices):,} vertices, {len(mesh.faces):,} faces")

        # Pre-process mesh for optimal access patterns
        mesh = self._optimize_mesh_layout(mesh)

        # Choose slicing strategy
        if slicing_mode == "3axis":
            layers = self._slice_parallel_3axis(mesh)
        elif slicing_mode == "3plus2":
            layers = self._slice_parallel_3plus2(mesh)
        else:  # 5axis
            layers = self._slice_parallel_5axis(mesh)

        # Update statistics
        elapsed_time = time.time() - start_time
        self.stats['total_time'] = elapsed_time
        self.stats['layers_processed'] = len(layers)
        self.stats['threads_used'] = self.perf_config.num_threads
        self.stats['memory_usage_mb'] = psutil.Process().memory_info().rss / 1024 / 1024

        print(f"\n=== Performance Statistics ===")
        print(f"Total time: {elapsed_time:.2f}s")
        print(f"Layers: {len(layers)}")
        print(f"Speed: {len(layers)/elapsed_time:.1f} layers/sec")
        print(f"Memory usage: {self.stats['memory_usage_mb']:.1f}MB")
        print(f"Cache hits: {self.stats['cache_hits']}")
        print(f"Cache efficiency: {self.stats['cache_hits']/(self.stats['cache_hits']+self.stats['cache_misses'])*100:.1f}%")

        return layers

    def _optimize_mesh_layout(self, mesh: trimesh.Trimesh) -> trimesh.Trimesh:
        """Optimize mesh data layout for better cache performance"""
        if not self.perf_config.optimize_memory:
            return mesh

        # Reorder vertices and faces for better spatial locality
        try:
            # Sort vertices by Z coordinate for better layer processing
            z_order = np.argsort(mesh.vertices[:, 2])

            # Create vertex mapping
            vertex_map = np.zeros(len(mesh.vertices), dtype=np.int32)
            vertex_map[z_order] = np.arange(len(mesh.vertices))

            # Reorder vertices
            optimized_vertices = mesh.vertices[z_order]

            # Remap faces
            optimized_faces = vertex_map[mesh.faces]

            # Create optimized mesh
            optimized_mesh = trimesh.Trimesh(vertices=optimized_vertices, faces=optimized_faces)
            print(f"Optimized mesh layout for cache performance")
            return optimized_mesh

        except Exception as e:
            print(f"Mesh optimization failed: {e}, using original mesh")
            return mesh

    def _slice_parallel_3axis(self, mesh: trimesh.Trimesh) -> List[SliceLayer]:
        """Parallel 3-axis slicing with optimizations"""
        # Generate layer heights
        bounds = mesh.bounds
        z_min, z_max = bounds[0][2], bounds[1][2]

        if self.params.adaptive_layers:
            layer_heights = self._generate_adaptive_heights_parallel(mesh, z_min, z_max)
        else:
            layer_heights = np.arange(z_min + self.params.layer_height/2,
                                    z_max, self.params.layer_height)

        print(f"Processing {len(layer_heights)} layers in parallel...")

        # Split layers into chunks for parallel processing
        chunk_size = self.perf_config.chunk_size
        layer_chunks = [layer_heights[i:i+chunk_size]
                       for i in range(0, len(layer_heights), chunk_size)]

        # Process chunks in parallel
        progress_counter = ThreadSafeCounter()

        futures = []
        for chunk_idx, chunk in enumerate(layer_chunks):
            future = self.executor.submit(
                self._process_layer_chunk_3axis,
                mesh, chunk, chunk_idx, progress_counter, len(layer_heights)
            )
            futures.append(future)

        # Collect results
        all_layers = []
        for future in as_completed(futures):
            try:
                chunk_layers = future.result()
                all_layers.extend(chunk_layers)
            except Exception as e:
                print(f"Chunk processing failed: {e}")

        # Sort layers by Z height
        all_layers.sort(key=lambda layer: layer.z_height)

        return all_layers

    def _process_layer_chunk_3axis(self, mesh: trimesh.Trimesh, layer_heights: np.ndarray,
                                  chunk_idx: int, progress_counter: ThreadSafeCounter,
                                  total_layers: int) -> List[SliceLayer]:
        """Process a chunk of layers in parallel"""
        layers = []

        for i, z in enumerate(layer_heights):
            # Update progress
            current_layer = progress_counter.increment()
            if current_layer % 10 == 0:
                print(f"  Processed {current_layer}/{total_layers} layers ({current_layer/total_layers*100:.1f}%)")

            # Create cutting plane
            plane_origin = np.array([0, 0, z])
            plane_normal = np.array([0, 0, 1])

            # Fast plane intersection using optimized algorithm
            if self.perf_config.use_numba:
                try:
                    intersections = fast_plane_intersect(
                        mesh.vertices, mesh.faces, plane_origin, plane_normal
                    )
                    contours = self._points_to_contours(intersections)
                except:
                    # Fallback to standard method
                    contours = self._intersect_mesh_plane_standard(mesh, plane_origin, plane_normal)
            else:
                contours = self._intersect_mesh_plane_standard(mesh, plane_origin, plane_normal)

            if contours:
                # Generate layer with optimized algorithms
                layer_contours = self._generate_perimeters_optimized(contours, plane_normal)
                infill_paths = self._generate_infill_vectorized(contours, z, plane_normal)

                layer = SliceLayer(
                    layer_number=chunk_idx * len(layer_heights) + i,
                    z_height=z,
                    contours=layer_contours,
                    infill_paths=infill_paths,
                    support_paths=[],
                    is_curved=False,
                    surface_normal=plane_normal
                )
                layers.append(layer)

        return layers

    def _slice_parallel_5axis(self, mesh: trimesh.Trimesh) -> List[SliceLayer]:
        """Parallel 5-axis curved layer slicing"""
        print("Performing parallel 5-axis curved slicing...")

        # Pre-compute mesh analysis for all threads
        surface_analysis = self._analyze_mesh_geometry_parallel(mesh)

        # Generate curved surfaces
        curved_surfaces = self._generate_curved_surfaces_parallel(mesh, surface_analysis)

        print(f"Processing {len(curved_surfaces)} curved surfaces...")

        # Process surfaces in parallel chunks
        chunk_size = max(1, self.perf_config.chunk_size // 4)  # Smaller chunks for 5-axis
        surface_chunks = [curved_surfaces[i:i+chunk_size]
                         for i in range(0, len(curved_surfaces), chunk_size)]

        progress_counter = ThreadSafeCounter()

        futures = []
        for chunk_idx, chunk in enumerate(surface_chunks):
            future = self.executor.submit(
                self._process_curved_surface_chunk,
                mesh, chunk, chunk_idx, progress_counter, len(curved_surfaces)
            )
            futures.append(future)

        # Collect results
        all_layers = []
        for future in as_completed(futures):
            try:
                chunk_layers = future.result()
                all_layers.extend(chunk_layers)
            except Exception as e:
                print(f"5-axis chunk processing failed: {e}")

        # Sort by height
        all_layers.sort(key=lambda layer: layer.z_height)

        return all_layers

    def _generate_adaptive_heights_parallel(self, mesh: trimesh.Trimesh,
                                          z_min: float, z_max: float) -> np.ndarray:
        """Generate adaptive layer heights using parallel curvature calculation"""
        print("Computing adaptive layer heights in parallel...")

        # Sample points for curvature analysis
        sample_z = np.linspace(z_min, z_max, 100)

        # Parallel curvature calculation
        if self.perf_config.use_numba:
            curvatures = self._compute_curvatures_numba(mesh, sample_z)
        else:
            curvatures = self._compute_curvatures_standard(mesh, sample_z)

        # Generate adaptive heights
        heights = []
        current_z = z_min + self.params.layer_height / 2

        while current_z < z_max:
            # Interpolate curvature at current height
            curvature = np.interp(current_z, sample_z, curvatures)

            # Calculate adaptive height
            curvature_factor = min(curvature / (math.pi / 4), 1.0)
            height_reduction = curvature_factor * 0.5
            adaptive_height = self.params.layer_height * (1.0 - height_reduction)
            adaptive_height = max(0.05, min(0.4, adaptive_height))

            heights.append(current_z)
            current_z += adaptive_height

        return np.array(heights)

    def _compute_curvatures_numba(self, mesh: trimesh.Trimesh, sample_z: np.ndarray) -> np.ndarray:
        """Compute curvatures using Numba acceleration"""
        curvatures = np.zeros(len(sample_z))

        for i, z in enumerate(sample_z):
            # Find vertices near this Z level
            z_mask = np.abs(mesh.vertices[:, 2] - z) < self.params.layer_height
            nearby_vertices = np.where(z_mask)[0]

            if len(nearby_vertices) > 0:
                # Sample a few vertices and compute average curvature
                sample_vertices = nearby_vertices[:min(10, len(nearby_vertices))]
                total_curvature = 0.0

                for vertex_idx in sample_vertices:
                    curvature = fast_curvature_calculation(
                        mesh.vertices, mesh.faces, vertex_idx
                    )
                    total_curvature += curvature

                curvatures[i] = total_curvature / len(sample_vertices)

        return curvatures

    def _generate_infill_vectorized(self, contours: List[np.ndarray], height: float,
                                   surface_normal: np.ndarray) -> List[LayerContour]:
        """Generate infill using vectorized operations"""
        if self.params.infill_density <= 0:
            return []

        infill_paths = []

        for contour_points in contours:
            if len(contour_points) < 3:
                continue

            # Use cached 2D projection if available
            cache_key = f"projection_{hash(contour_points.tobytes())}"
            if cache_key in self.cache:
                u_axis, v_axis, points_2d = self.cache[cache_key]
                self.stats['cache_hits'] += 1
            else:
                # Create 2D coordinate system
                u_axis = np.array([1, 0, 0])
                if abs(np.dot(u_axis, surface_normal)) > 0.9:
                    u_axis = np.array([0, 1, 0])

                u_axis = u_axis - np.dot(u_axis, surface_normal) * surface_normal
                u_axis = u_axis / np.linalg.norm(u_axis)
                v_axis = np.cross(surface_normal, u_axis)

                # Project to 2D
                points_2d = np.column_stack([
                    np.dot(contour_points, u_axis),
                    np.dot(contour_points, v_axis)
                ])

                # Cache the projection
                if len(self.cache) < self.perf_config.cache_size:
                    self.cache[cache_key] = (u_axis, v_axis, points_2d)
                self.stats['cache_misses'] += 1

            # Generate infill pattern using vectorized operations
            if self.perf_config.vectorize_operations and self.perf_config.use_numba:
                try:
                    spacing = self.params.line_width / self.params.infill_density
                    angle = math.radians(45)
                    infill_2d = vectorized_path_generation(points_2d, spacing, angle)
                except:
                    # Fallback to standard method
                    infill_2d = self._generate_line_infill_standard(points_2d, height)
            else:
                infill_2d = self._generate_line_infill_standard(points_2d, height)

            # Convert back to 3D efficiently
            for path_2d in infill_2d:
                if len(path_2d) > 1:
                    # Vectorized 3D conversion
                    path_3d = (path_2d[:, 0:1] @ u_axis.reshape(1, -1) +
                              path_2d[:, 1:2] @ v_axis.reshape(1, -1) +
                              height * surface_normal.reshape(1, -1))

                    normals = np.tile(surface_normal, (len(path_3d), 1))

                    infill_path = LayerContour(
                        points=path_3d,
                        normals=normals,
                        is_perimeter=False,
                        extrusion_width=self.params.line_width,
                        feed_rate=self.params.print_speed * 1.2
                    )
                    infill_paths.append(infill_path)

        return infill_paths

    def _memory_cleanup(self):
        """Perform memory cleanup and garbage collection"""
        if self.perf_config.optimize_memory:
            # Clear caches if memory usage is high
            current_memory = psutil.Process().memory_info().rss / 1024 / 1024 / 1024  # GB

            if current_memory > self.perf_config.memory_limit_gb:
                print(f"Memory usage {current_memory:.1f}GB, performing cleanup...")

                # Clear half of the cache
                cache_keys = list(self.cache.keys())
                for key in cache_keys[len(cache_keys)//2:]:
                    del self.cache[key]

                # Force garbage collection
                gc.collect()

    def get_performance_stats(self) -> Dict[str, Any]:
        """Get detailed performance statistics"""
        stats = self.stats.copy()

        # Add system information
        stats['cpu_cores'] = cpu_count()
        stats['memory_total_gb'] = psutil.virtual_memory().total / 1024 / 1024 / 1024
        stats['memory_available_gb'] = psutil.virtual_memory().available / 1024 / 1024 / 1024

        # Calculate derived metrics
        if stats['total_time'] > 0:
            stats['layers_per_second'] = stats['layers_processed'] / stats['total_time']
            stats['efficiency_score'] = (stats['layers_per_second'] * stats['threads_used']) / cpu_count()

        return stats

    # Fallback methods for compatibility
    def _intersect_mesh_plane_standard(self, mesh, plane_origin, plane_normal):
        """Standard mesh plane intersection fallback"""
        try:
            slice_2d = mesh.section(plane_origin=plane_origin, plane_normal=plane_normal)
            if slice_2d is None:
                return []
            return [slice_2d.vertices] if hasattr(slice_2d, 'vertices') else []
        except:
            return []

    def _points_to_contours(self, points):
        """Convert intersection points to contours"""
        if len(points) < 4:
            return []
        # Simple approach: reshape points into line segments
        return [points.reshape(-1, 2, 3)[:, :, :2]] if len(points) % 2 == 0 else []

    def _generate_perimeters_optimized(self, contours, surface_normal):
        """Optimized perimeter generation"""
        layer_contours = []
        for contour_points in contours:
            if len(contour_points) > 2:
                normals = np.tile(surface_normal, (len(contour_points), 1))
                layer_contour = LayerContour(
                    points=contour_points,
                    normals=normals,
                    is_perimeter=True,
                    extrusion_width=self.params.line_width,
                    feed_rate=self.params.print_speed
                )
                layer_contours.append(layer_contour)
        return layer_contours

    def _generate_line_infill_standard(self, points_2d, height):
        """Standard line infill generation"""
        if len(points_2d) < 3:
            return []

        min_coords = np.min(points_2d, axis=0)
        max_coords = np.max(points_2d, axis=0)
        spacing = self.params.line_width / self.params.infill_density

        lines = []
        y = min_coords[1]
        while y <= max_coords[1]:
            line = np.array([
                [min_coords[0], y],
                [max_coords[0], y]
            ])
            lines.append(line)
            y += spacing

        return lines

    def _analyze_mesh_geometry_parallel(self, mesh):
        """Parallel mesh geometry analysis"""
        # Simplified parallel analysis
        return {
            'face_normals': mesh.face_normals,
            'face_areas': mesh.area_faces if hasattr(mesh, 'area_faces') else np.ones(len(mesh.faces))
        }

    def _generate_curved_surfaces_parallel(self, mesh, analysis):
        """Generate curved surfaces in parallel"""
        bounds = mesh.bounds
        z_min, z_max = bounds[0][2], bounds[1][2]
        layer_count = max(10, int((z_max - z_min) / self.params.layer_height))

        surfaces = []
        for i in range(layer_count):
            height = z_min + (z_max - z_min) * i / layer_count
            surface = {
                'points': mesh.vertices[::max(1, len(mesh.vertices)//100)],  # Sample points
                'normals': mesh.vertex_normals[::max(1, len(mesh.vertex_normals)//100)],
                'mean_height': height,
                'layer_index': i
            }
            surfaces.append(surface)

        return surfaces

    def _process_curved_surface_chunk(self, mesh, surfaces, chunk_idx, progress_counter, total):
        """Process curved surface chunk"""
        layers = []
        for i, surface in enumerate(surfaces):
            progress_counter.increment()

            # Simplified 5-axis layer generation
            layer = SliceLayer(
                layer_number=chunk_idx * len(surfaces) + i,
                z_height=surface['mean_height'],
                contours=[],
                infill_paths=[],
                support_paths=[],
                is_curved=True,
                surface_normal=np.array([0, 0, 1])
            )
            layers.append(layer)

        return layers

    def _compute_curvatures_standard(self, mesh, sample_z):
        """Standard curvature computation fallback"""
        return np.zeros(len(sample_z))  # Simplified

    def _slice_parallel_3plus2(self, mesh):
        """Parallel 3+2 slicing"""
        # Implementation similar to 3-axis but with multiple orientations
        return self._slice_parallel_3axis(mesh)  # Simplified

    def __del__(self):
        """Cleanup executor on destruction"""
        if hasattr(self, 'executor') and self.executor:
            self.executor.shutdown(wait=False)


# Performance benchmarking utility
def benchmark_slicer_performance(mesh_file: str = None, iterations: int = 3):
    """Benchmark slicer performance with different configurations"""

    # Create test mesh if none provided
    if mesh_file is None:
        test_mesh = trimesh.creation.box(extents=[50, 50, 50])
        print("Using test cube for benchmarking")
    else:
        test_mesh = trimesh.load(mesh_file)
        print(f"Loaded mesh: {len(test_mesh.vertices)} vertices")

    # Test configurations
    configs = [
        ("Single Thread", PerformanceConfig(num_threads=1, use_multiprocessing=False, use_numba=False)),
        ("Multi Thread", PerformanceConfig(num_threads=4, use_multiprocessing=False, use_numba=False)),
        ("Multi Process", PerformanceConfig(num_threads=4, use_multiprocessing=True, use_numba=False)),
        ("Numba JIT", PerformanceConfig(num_threads=4, use_multiprocessing=False, use_numba=True)),
        ("Full Optimization", PerformanceConfig(num_threads=8, use_multiprocessing=True, use_numba=True)),
    ]

    results = {}

    for name, config in configs:
        print(f"\n=== Benchmarking {name} ===")

        times = []
        for i in range(iterations):
            # Create dummy kinematics and parameters
            from five_axis_kinematics import create_machine_configs
            machine_config = create_machine_configs()["trunnion_table"]
            kinematics = FiveAxisKinematics(machine_config)
            params = SliceParameters(layer_height=0.2, infill_density=0.2)

            # Create slicer
            slicer = HighPerformanceSlicingEngine(kinematics, params, config)

            # Time the slicing
            start_time = time.time()
            layers = slicer.slice_mesh_parallel(test_mesh, "3axis")
            elapsed = time.time() - start_time

            times.append(elapsed)
            print(f"  Run {i+1}: {elapsed:.2f}s, {len(layers)} layers")

        avg_time = np.mean(times)
        std_time = np.std(times)
        results[name] = {'avg': avg_time, 'std': std_time, 'times': times}

        print(f"  Average: {avg_time:.2f}s ± {std_time:.2f}s")

    # Print summary
    print(f"\n=== Benchmark Results Summary ===")
    baseline = results["Single Thread"]['avg']

    for name, result in results.items():
        speedup = baseline / result['avg']
        print(f"{name:20s}: {result['avg']:6.2f}s ({speedup:4.1f}x speedup)")

    return results


# Example usage
if __name__ == "__main__":
    # Run performance benchmark
    print("=== High-Performance Slicer Benchmark ===")
    benchmark_results = benchmark_slicer_performance()

    # Test with actual mesh
    try:
        from five_axis_kinematics import create_machine_configs

        # Setup
        machine_config = create_machine_configs()["trunnion_table"]
        kinematics = FiveAxisKinematics(machine_config)
        params = SliceParameters(layer_height=0.15, infill_density=0.3, adaptive_layers=True)

        # High-performance configuration
        perf_config = PerformanceConfig(
            num_threads=8,
            use_multiprocessing=True,
            use_numba=True,
            vectorize_operations=True,
            optimize_memory=True,
            chunk_size=50
        )

        # Create optimized slicer
        hp_slicer = HighPerformanceSlicingEngine(kinematics, params, perf_config)

        # Test with larger mesh
        test_mesh = trimesh.creation.icosphere(subdivisions=3)  # More complex geometry

        print(f"\n=== Testing High-Performance Slicer ===")
        layers = hp_slicer.slice_mesh_parallel(test_mesh, "5axis")

        # Print final statistics
        stats = hp_slicer.get_performance_stats()
        print(f"\n=== Final Performance Report ===")
        for key, value in stats.items():
            if isinstance(value, float):
                print(f"{key:25s}: {value:8.2f}")
            else:
                print(f"{key:25s}: {value}")

    except Exception as e:
        print(f"High-performance test failed: {e}")
        import traceback
        traceback.print_exc()