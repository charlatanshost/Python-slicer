#!/usr/bin/env python3
"""
Test 5-axis non-planar slicing with benchy model to understand layer line behavior
"""

import sys
import os
from pathlib import Path

# Add src directory to Python path
src_path = Path(__file__).parent / "src"
sys.path.insert(0, str(src_path))

def test_5axis_benchy():
    """Test 5-axis non-planar slicing with benchy model."""
    try:
        print("Testing 5-axis non-planar slicing with benchy...")

        from PyQt6.QtWidgets import QApplication
        from PyQt6.QtCore import QTimer
        from gui.clean_slicer_gui import Clean5AxisSlicerGUI
        import trimesh

        # Create application
        app = QApplication(sys.argv)
        window = Clean5AxisSlicerGUI()

        # Load benchy model
        benchy_path = Path("3dbenchy.stl")
        if benchy_path.exists():
            mesh = trimesh.load(str(benchy_path))
            window.mesh = mesh
            window.original_mesh = mesh.copy()

            print(f"Benchy loaded: Z-range {mesh.bounds[0][2]:.1f} to {mesh.bounds[1][2]:.1f}mm")
            print(f"GUI Layer height: {window.layer_height.value()}mm")

            # Configure for 5-axis non-planar
            window.current_mode = "5axis"
            window.mode_5axis.setChecked(True)

            # Set non-planar mode
            nonplanar_combo = window.nonplanar_mode
            for i in range(nonplanar_combo.count()):
                if "5-Axis Non-planar" in nonplanar_combo.itemText(i):
                    nonplanar_combo.setCurrentIndex(i)
                    break

            print(f"Slicing mode: {window.current_mode}")
            print(f"Non-planar mode: {window.nonplanar_mode.currentText()}")

            def analyze_5axis_slicing():
                try:
                    print("\n=== Starting 5-axis non-planar slicing ===")
                    window.start_slicing()

                    # Wait longer for 5-axis slicing to complete
                    QTimer.singleShot(15000, analyze_results)

                except Exception as e:
                    print(f"ERROR starting 5-axis slicing: {e}")
                    app.quit()

            def analyze_results():
                try:
                    print("\n=== Analyzing 5-axis Results ===")

                    if hasattr(window, 'current_layers') and window.current_layers:
                        print(f"Total layers generated: {len(window.current_layers)}")

                        # Analyze layer structure
                        z_heights = []
                        chunk_indices = set()

                        for i, layer in enumerate(window.current_layers):
                            if isinstance(layer, dict):
                                z_height = layer.get('z_height')
                                chunk_index = layer.get('chunk_index')

                                if z_height is not None:
                                    z_heights.append(z_height)
                                if chunk_index is not None:
                                    chunk_indices.add(chunk_index)

                                # Show first few layers
                                if i < 10:
                                    mode = layer.get('mode', 'unknown')
                                    print(f"  Layer {i}: Z={z_height:.3f}, chunk={chunk_index}, mode={mode}")

                        if z_heights:
                            print(f"\nZ-height analysis:")
                            print(f"  Range: {min(z_heights):.3f} to {max(z_heights):.3f}mm")
                            print(f"  Unique Z-heights: {len(set(z_heights))}")
                            print(f"  Total layers: {len(z_heights)}")

                            # Check if Z-heights exceed mesh bounds
                            mesh_z_max = mesh.bounds[1][2]
                            exceeding_layers = [z for z in z_heights if z > mesh_z_max]
                            if exceeding_layers:
                                print(f"  WARNING: {len(exceeding_layers)} layers exceed mesh bounds!")
                                print(f"    Mesh max Z: {mesh_z_max:.3f}mm")
                                print(f"    Max layer Z: {max(exceeding_layers):.3f}mm")

                        if chunk_indices:
                            print(f"\nChunk analysis:")
                            print(f"  Found {len(chunk_indices)} chunks: {sorted(chunk_indices)}")

                            # Analyze each chunk
                            for chunk_idx in sorted(chunk_indices):
                                chunk_layers = [l for l in window.current_layers
                                              if l.get('chunk_index') == chunk_idx]
                                chunk_z_heights = [l.get('z_height') for l in chunk_layers
                                                 if l.get('z_height') is not None]

                                if chunk_z_heights:
                                    print(f"    Chunk {chunk_idx}: {len(chunk_layers)} layers, "
                                          f"Z={min(chunk_z_heights):.3f}-{max(chunk_z_heights):.3f}mm")

                        # Check for 5-axis specific data
                        nonplanar_count = 0
                        for layer in window.current_layers[:20]:  # Check first 20 layers
                            if isinstance(layer, dict):
                                if layer.get('mode') == '5axis_nonplanar':
                                    nonplanar_count += 1
                                    if 'plane_origin' in layer:
                                        origin = layer['plane_origin']
                                        print(f"  Non-planar layer: plane_origin={origin}")
                                        break

                        print(f"\n5-axis non-planar layers detected: {nonplanar_count}")

                        # Identify the issue
                        if len(window.current_layers) > 300:
                            print(f"\n*** ISSUE IDENTIFIED ***")
                            print(f"Too many layers ({len(window.current_layers)}) suggests:")
                            print(f"  1. Multiple chunks being combined incorrectly")
                            print(f"  2. Layer height being overridden to smaller value")
                            print(f"  3. 5-axis surfaces creating duplicate/overlapping layers")

                    else:
                        print("ERROR: No layers generated in 5-axis mode!")

                except Exception as e:
                    print(f"ERROR analyzing results: {e}")
                    import traceback
                    traceback.print_exc()

                app.quit()

            # Start analysis after GUI loads
            QTimer.singleShot(1000, analyze_5axis_slicing)
            QTimer.singleShot(30000, app.quit)  # 30-second timeout

            app.exec()

        else:
            print("ERROR - 3dbenchy.stl not found")

    except Exception as e:
        print(f"ERROR: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_5axis_benchy()