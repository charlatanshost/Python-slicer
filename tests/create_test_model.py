"""
Create simple test models for testing the slicer
"""

import trimesh
import numpy as np


def create_test_cube(size=20.0):
    """Create a simple cube for testing"""
    cube = trimesh.creation.box(extents=[size, size, size])
    return cube


def create_test_cylinder(radius=10.0, height=20.0):
    """Create a simple cylinder for testing"""
    cylinder = trimesh.creation.cylinder(radius=radius, height=height)
    return cylinder


def create_test_sphere(radius=10.0):
    """Create a simple sphere for testing"""
    sphere = trimesh.creation.uv_sphere(radius=radius)
    return sphere


def save_test_models():
    """Create and save test models"""

    # Create test cube
    cube = create_test_cube(20.0)
    cube.export('test_cube.stl')
    print("Created test_cube.stl")

    # Create test cylinder
    cylinder = create_test_cylinder(10.0, 20.0)
    cylinder.export('test_cylinder.stl')
    print("Created test_cylinder.stl")

    # Create test sphere
    sphere = create_test_sphere(10.0)
    sphere.export('test_sphere.stl')
    print("Created test_sphere.stl")


if __name__ == "__main__":
    save_test_models()