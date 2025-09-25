#!/usr/bin/env python3
"""
Non-planar Slicing Demo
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


def quick_slice_demo(input_file: str):
    """Quick demo slicing the same model in different modes"""
    if not Path(input_file).exists():
        print(f"Error: File '{input_file}' not found")
        return

    print(f"Quick Demo: Slicing '{input_file}' in different modes")
    print("=" * 60)

    # Load mesh once
    mesh_handler = MeshHandler(input_file)

    configs = [
        ("3axis_planar", "3axis", "planar", "Standard 3-axis"),
        ("3axis_nonplanar", "3axis", "3axis_nonplanar", "3-axis curved layers"),
        ("5axis_planar", "5axis", "planar", "5-axis indexed"),
        ("5axis_nonplanar", "5axis", "5axis_nonplanar", "5-axis surface following")
    ]

    for config_name, mode, nonplanar, description in configs:
        print(f"⚙️  {description}...")

        # Create configuration
        config = SlicerConfig()
        config.slicing_mode = mode
        config.nonplanar_mode = nonplanar
        config.layer_height = 0.2

        try:
            # Slice
            slicer = SlicerCore(config)
            toolpaths = slicer.slice_mesh(mesh_handler.mesh)

            # Generate G-code
            output_file = f"demo_{config_name}.gcode"
            gcode_writer = GCodeWriter(config)
            gcode_writer.write_gcode(toolpaths, output_file)

            print(f"   ✅ Generated: {output_file} ({len(toolpaths)} layers)")

        except Exception as e:
            print(f"   ❌ Error: {e}")

        print()


def bend_gcode_demo(input_gcode: str):
    """Demonstrate G-code bending for existing planar files"""
    if not Path(input_gcode).exists():
        print(f"❌ Error: G-code file '{input_gcode}' not found")
        return

    print(f"🔄 G-code Bending Demo: Converting '{input_gcode}' to non-planar")
    print("━" * 60)

    # Define different bend profiles
    bend_profiles = [
        ("gentle_curve", [(0, 0), (10, 15), (20, 30)], "Gentle curve"),
        ("steep_curve", [(0, 0), (5, 20), (15, 40)], "Steep curve"),
        ("wave_pattern", [(0, 0), (5, 20), (10, 0), (15, -15), (20, 0)], "Wave pattern"),
        ("hull_curve", [(0, 0), (8, 25), (16, 35), (24, 20)], "Hull-like curve")
    ]

    for profile_name, profile_data, description in bend_profiles:
        output_file = f"bent_{profile_name}.gcode"

        print(f"📐 {description}: {profile_data}")

        try:
            bend_gcode_for_3axis(input_gcode, output_file, profile_data)
            print(f"   ✅ Generated: {output_file}")

        except Exception as e:
            print(f"   ❌ Error: {e}")

        print()


def interactive_mode():
    """Interactive mode for testing different configurations"""
    print("🎮 Interactive Non-planar Slicing Mode")
    print("━" * 40)

    while True:
        print("\nSelect mode:")
        print("1. 3-axis planar")
        print("2. 3-axis non-planar")
        print("3. 5-axis planar")
        print("4. 5-axis non-planar")
        print("5. Bend existing G-code")
        print("0. Exit")

        choice = input("\nEnter choice (0-5): ").strip()

        if choice == '0':
            break
        elif choice in ['1', '2', '3', '4']:
            model_file = input("Enter STL/OBJ file path: ").strip()
            if not Path(model_file).exists():
                print(f"❌ File not found: {model_file}")
                continue

            config = SlicerConfig()
            config.layer_height = float(input("Layer height (mm, default 0.2): ") or "0.2")

            mode_map = {
                '1': ('3axis', 'planar'),
                '2': ('3axis', '3axis_nonplanar'),
                '3': ('5axis', 'planar'),
                '4': ('5axis', '5axis_nonplanar')
            }

            config.slicing_mode, config.nonplanar_mode = mode_map[choice]

            if choice == '2':  # 3-axis non-planar
                config.max_slope_3axis = float(input("Max slope (degrees, default 45): ") or "45")

            output_file = input("Output G-code file (default: output.gcode): ").strip() or "output.gcode"

            try:
                print("🔄 Slicing...")
                mesh_handler = MeshHandler(model_file)
                slicer = SlicerCore(config)
                toolpaths = slicer.slice_mesh(mesh_handler.mesh)

                gcode_writer = GCodeWriter(config)
                gcode_writer.write_gcode(toolpaths, output_file)

                print(f"✅ Success! Generated {output_file} with {len(toolpaths)} layers")

            except Exception as e:
                print(f"❌ Error: {e}")

        elif choice == '5':
            gcode_file = input("Enter G-code file path: ").strip()
            if not Path(gcode_file).exists():
                print(f"❌ File not found: {gcode_file}")
                continue

            print("Define bend profile (z_height, angle_degrees):")
            profile = []
            while True:
                point = input("Enter point (z,angle) or 'done': ").strip()
                if point.lower() == 'done':
                    break
                try:
                    z, angle = map(float, point.split(','))
                    profile.append((z, angle))
                except ValueError:
                    print("❌ Invalid format. Use: z,angle")

            if profile:
                output_file = input("Output file (default: bent_output.gcode): ").strip() or "bent_output.gcode"
                try:
                    bend_gcode_for_3axis(gcode_file, output_file, profile)
                    print(f"✅ Success! Generated {output_file}")
                except Exception as e:
                    print(f"❌ Error: {e}")

        else:
            print("❌ Invalid choice")


def main():
    parser = argparse.ArgumentParser(description='Non-planar Slicing Demo')
    parser.add_argument('--demo-modes', action='store_true', help='Show available modes')
    parser.add_argument('--quick-demo', help='Quick demo with STL file')
    parser.add_argument('--bend-demo', help='G-code bending demo')
    parser.add_argument('--interactive', action='store_true', help='Interactive mode')

    args = parser.parse_args()

    if args.demo_modes:
        demo_modes()
    elif args.quick_demo:
        quick_slice_demo(args.quick_demo)
    elif args.bend_demo:
        bend_gcode_demo(args.bend_demo)
    elif args.interactive:
        interactive_mode()
    else:
        print("Non-planar Slicing Demo")
        print("Use --help to see available options")
        print()
        print("Quick examples:")
        print("  python nonplanar_demo.py --demo-modes")
        print("  python nonplanar_demo.py --quick-demo model.stl")
        print("  python nonplanar_demo.py --bend-demo planar.gcode")
        print("  python nonplanar_demo.py --interactive")


if __name__ == "__main__":
    main()