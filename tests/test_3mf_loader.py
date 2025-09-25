#!/usr/bin/env python3
"""
Test script for 3MF file loading
Use this to debug 3MF file loading issues
"""

import sys
from pathlib import Path
from advanced_mesh_handler import AdvancedMeshHandler
import traceback


def test_3mf_file(file_path):
    """Test loading a 3MF file and report detailed results"""

    print(f"Testing 3MF file: {file_path}")
    print("=" * 50)

    # Check if file exists
    if not Path(file_path).exists():
        print(f"ERROR: File does not exist: {file_path}")
        return False

    print(f"File size: {Path(file_path).stat().st_size:,} bytes")

    try:
        # Try to load with AdvancedMeshHandler
        print("\nCreating AdvancedMeshHandler...")
        handler = AdvancedMeshHandler(file_path)

        # Check if mesh attribute exists
        print(f"Has 'mesh' attribute: {hasattr(handler, 'mesh')}")

        if hasattr(handler, 'mesh'):
            print(f"Mesh is not None: {handler.mesh is not None}")

            if handler.mesh is not None:
                print(f"Mesh type: {type(handler.mesh)}")
                print(f"Vertices: {len(handler.mesh.vertices):,}")
                print(f"Faces: {len(handler.mesh.faces):,}")
                print(f"Volume: {handler.mesh.volume:.2f} mm^3")
                print(f"Is watertight: {handler.mesh.is_watertight}")
                print(f"Is valid: {handler.mesh.is_winding_consistent}")

                # Get mesh bounds
                bounds = handler.mesh.bounds
                size = bounds[1] - bounds[0]
                print(f"Size: {size[0]:.1f} x {size[1]:.1f} x {size[2]:.1f} mm")

        # Check metadata
        metadata = handler.get_metadata()
        if metadata:
            print(f"\nMetadata ({len(metadata)} items):")
            for key, value in metadata.items():
                print(f"  {key}: {value}")
        else:
            print("\nNo metadata found")

        # Check print settings
        settings = handler.get_print_settings()
        if settings:
            print(f"\nPrint Settings ({len(settings)} items):")
            for key, value in list(settings.items())[:10]:  # Show first 10
                print(f"  {key}: {value}")
            if len(settings) > 10:
                print(f"  ... and {len(settings) - 10} more settings")
        else:
            print("\nNo print settings found")

        # Check materials
        materials = handler.get_materials()
        if materials:
            print(f"\nMaterials ({len(materials)} items):")
            for name, material in materials.items():
                print(f"  {name}: {material}")
        else:
            print("\nNo materials found")

        # Check multiple meshes
        mesh_count = handler.get_mesh_count()
        print(f"\nTotal meshes: {mesh_count}")

        print("\n" + "=" * 20 + " SUCCESS " + "=" * 20)
        return True

    except Exception as e:
        print(f"\n" + "=" * 20 + " ERROR " + "=" * 20)
        print(f"Error: {e}")
        print("\nFull traceback:")
        traceback.print_exc()
        return False


def main():
    """Main function"""
    if len(sys.argv) > 1:
        # Test specific file
        file_path = sys.argv[1]
        test_3mf_file(file_path)
    else:
        # Test our created files
        print("Testing created 3MF files...\n")

        test_files = [
            "test_cube.3mf",
            "test_cylinder_with_settings.3mf"
        ]

        for test_file in test_files:
            if Path(test_file).exists():
                success = test_3mf_file(test_file)
                print()
            else:
                print(f"Test file not found: {test_file}")
                print("Run 'python create_test_3mf.py' first\n")


if __name__ == "__main__":
    main()