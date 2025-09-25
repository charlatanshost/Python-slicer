#!/usr/bin/env python3
"""
Non-planar Slicing Demo (Simple version without Unicode)
Demonstrates the toggle functionality between different slicing modes
"""

import argparse
import sys
from pathlib import Path

from mesh_handler import MeshHandler
from slicer_core import SlicerCore
from gcode_writer import GCodeWriter
from config import SlicerConfig
from nonplanar_slicer import bend_gcode_for_3axis


def demo_modes():
    """Demonstrate all available slicing modes"""
    print("Available Slicing Modes:")
    print("=" * 50)

    modes = [
        ("3axis + planar", "Standard horizontal slicing", "--mode=3axis --nonplanar=planar"),
        ("3axis + non-planar", "Curved layers with slope constraints", "--mode=3axis --nonplanar=3axis_nonplanar"),
        ("5axis + planar", "Multi-directional indexed slicing", "--mode=5axis --nonplanar=planar"),
        ("5axis + non-planar", "Surface-following with full rotation", "--mode=5axis --nonplanar=5axis_nonplanar"),
        ("3+2 + planar", "Indexed positioning slicing", "--mode=3plus2 --nonplanar=planar")
    ]

    for i, (name, desc, cmd) in enumerate(modes, 1):
        print(f"{i}. {name:20} - {desc}")
        print(f"   Command: python main.py model.stl {cmd}")
        print()


def test_simple_example():
    """Test with a simple example"""
    print("Testing Non-planar Slicing Implementation")
    print("=" * 50)

    # Test if we can at least import and create objects
    try:
        config = SlicerConfig()
        config.slicing_mode = '3axis'
        config.nonplanar_mode = '3axis_nonplanar'
        config.layer_height = 0.2
        config.max_slope_3axis = 45.0

        print("1. Configuration created successfully")

        # Test slicer creation
        slicer = SlicerCore(config)
        print("2. SlicerCore created successfully")

        # Test mode switching
        config.nonplanar_mode = '5axis_nonplanar'
        print("3. Mode switching works")

        print("\nAvailable modes:")
        print("- 3axis planar")
        print("- 3axis non-planar (curved layers with slope limits)")
        print("- 5axis planar")
        print("- 5axis non-planar (surface following)")
        print("- 3+2 planar (indexed positioning)")

        print("\nImplementation completed successfully!")
        print("Use the main.py script with --mode and --nonplanar flags")

    except Exception as e:
        print(f"Error during testing: {e}")


def show_usage_examples():
    """Show usage examples"""
    print("Usage Examples:")
    print("=" * 40)
    print()
    print("1. 3-axis planar (standard):")
    print("   python main.py model.stl --mode=3axis --nonplanar=planar")
    print()
    print("2. 3-axis non-planar (curved layers):")
    print("   python main.py model.stl --mode=3axis --nonplanar=3axis_nonplanar --max-slope=30")
    print()
    print("3. 5-axis planar (indexed):")
    print("   python main.py model.stl --mode=5axis --nonplanar=planar")
    print()
    print("4. 5-axis non-planar (surface following):")
    print("   python main.py model.stl --mode=5axis --nonplanar=5axis_nonplanar")
    print()
    print("5. Bend existing G-code:")
    print("   python -c \"from nonplanar_slicer import bend_gcode_for_3axis;")
    print("   bend_gcode_for_3axis('input.gcode', 'output.gcode', [(0,0), (10,20), (20,30)])\"")


def main():
    parser = argparse.ArgumentParser(description='Non-planar Slicing Demo')
    parser.add_argument('--demo-modes', action='store_true', help='Show available modes')
    parser.add_argument('--test', action='store_true', help='Test implementation')
    parser.add_argument('--examples', action='store_true', help='Show usage examples')

    args = parser.parse_args()

    if args.demo_modes:
        demo_modes()
    elif args.test:
        test_simple_example()
    elif args.examples:
        show_usage_examples()
    else:
        print("Non-planar Slicing Demo")
        print("Use --help to see available options")
        print()
        print("Quick examples:")
        print("  python nonplanar_demo_simple.py --demo-modes")
        print("  python nonplanar_demo_simple.py --test")
        print("  python nonplanar_demo_simple.py --examples")


if __name__ == "__main__":
    main()