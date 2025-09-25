#!/usr/bin/env python3
"""
Example usage of the 5-axis slicer
Demonstrates all three slicing modes with different models
"""

import subprocess
import sys
from pathlib import Path

def run_command(cmd, description):
    """Run a command and print status"""
    print(f"\n{description}")
    print("=" * 60)
    print(f"Command: {' '.join(cmd)}")
    print("-" * 60)

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, cwd=Path(__file__).parent)

        if result.returncode == 0:
            print("[SUCCESS]")
            # Print last few lines of output for confirmation
            lines = result.stdout.strip().split('\n')
            for line in lines[-3:]:
                if line.strip():
                    print(f"   {line}")
        else:
            print("[FAILED]")
            print(f"Error: {result.stderr}")
            return False

    except Exception as e:
        print(f"[EXCEPTION]: {e}")
        return False

    return True

def main():
    """Run comprehensive examples of the 5-axis slicer"""

    print("5-Axis Python Slicer - Example Usage")
    print("====================================")

    # Create test models first
    success = run_command(
        [sys.executable, "create_test_model.py"],
        "Creating test models (cube, cylinder, sphere)"
    )

    if not success:
        print("Failed to create test models. Exiting.")
        return

    # Example 1: Basic 3-axis slicing
    examples = [
        {
            "cmd": [sys.executable, "main.py", "test_cube.stl",
                   "--mode", "3axis", "--layer-height", "0.2",
                   "-o", "example_cube_3axis.gcode"],
            "desc": "Example 1: 3-axis slicing of cube (standard layer-by-layer)"
        },

        {
            "cmd": [sys.executable, "main.py", "test_cylinder.stl",
                   "--mode", "3axis", "--layer-height", "0.15",
                   "-o", "example_cylinder_3axis.gcode"],
            "desc": "Example 2: 3-axis cylinder with fine layer height (0.15mm)"
        },

        {
            "cmd": [sys.executable, "main.py", "test_cube.stl",
                   "--mode", "3plus2", "--layer-height", "0.3",
                   "-o", "example_cube_3plus2.gcode"],
            "desc": "Example 3: 3+2 indexed slicing (support-free cube printing)"
        },

        {
            "cmd": [sys.executable, "main.py", "test_cylinder.stl",
                   "--mode", "3plus2", "--layer-height", "0.25",
                   "-o", "example_cylinder_3plus2.gcode"],
            "desc": "Example 4: 3+2 indexed cylinder (multiple orientations)"
        },

        {
            "cmd": [sys.executable, "main.py", "test_sphere.stl",
                   "--mode", "5axis", "--layer-height", "0.2",
                   "-o", "example_sphere_5axis.gcode"],
            "desc": "Example 5: 5-axis continuous sphere (multidirectional slicing)"
        },

        {
            "cmd": [sys.executable, "main.py", "test_cube.stl",
                   "--mode", "5axis", "--layer-height", "0.15",
                   "-o", "example_cube_5axis.gcode"],
            "desc": "Example 6: 5-axis continuous cube (advanced chunking)"
        }
    ]

    # Run all examples
    successful = 0
    for i, example in enumerate(examples, 1):
        success = run_command(example["cmd"], example["desc"])
        if success:
            successful += 1

    # Summary
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print(f"Successfully completed: {successful}/{len(examples)} examples")

    if successful == len(examples):
        print("All examples completed successfully!")
        print("\nGenerated files:")

        gcode_files = [
            "example_cube_3axis.gcode",
            "example_cylinder_3axis.gcode",
            "example_cube_3plus2.gcode",
            "example_cylinder_3plus2.gcode",
            "example_sphere_5axis.gcode",
            "example_cube_5axis.gcode"
        ]

        for gcode_file in gcode_files:
            if Path(gcode_file).exists():
                size = Path(gcode_file).stat().st_size
                print(f"   [OK] {gcode_file} ({size:,} bytes)")
            else:
                print(f"   [MISSING] {gcode_file}")

        print("\nNext steps:")
        print("1. Load G-code files in a simulator (NC Viewer, etc.)")
        print("2. Verify toolpaths look correct")
        print("3. Test with actual 5-axis machine (if available)")
        print("4. Adjust settings in config.py as needed")

    else:
        print("WARNING: Some examples failed. Check error messages above.")

    print("\nFor more information, see README.md")

if __name__ == "__main__":
    main()