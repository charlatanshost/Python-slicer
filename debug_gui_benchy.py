#!/usr/bin/env python3
"""
Debug GUI slicing specifically for benchy model to identify why 909 layers are generated
"""

import sys
import os
from pathlib import Path

# Add src directory to Python path
src_path = Path(__file__).parent / "src"
sys.path.insert(0, str(src_path))

def debug_gui_benchy():
    """Debug GUI slicing with benchy model."""
    try:
        print("Debugging GUI slicing with benchy model...")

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

            print(f"Benchy loaded: {mesh.bounds}")
            print(f"Benchy Z-range: {mesh.bounds[0][2]:.3f} to {mesh.bounds[1][2]:.3f}")
            print(f"GUI Layer height setting: {window.layer_height.value()}")

            # Configure for testing
            window.current_mode = "3axis"
            window.mode_3axis.setChecked(True)

            # Store mesh bounds (like the GUI does)
            window.mesh_bounds = window.mesh.bounds
            window.z_min = window.mesh_bounds[0][2]  # Minimum Z coordinate
            window.z_max = window.mesh_bounds[1][2]  # Maximum Z coordinate
            window.layer_height_value = window.layer_height.value()  # Store for Z calculations

            def analyze_slicing_process():
                try:
                    print("\n=== Analyzing Slicing Process ===")

                    # Check what slicing mode and engine are being used
                    print(f"Current slicing mode: {window.current_mode}")
                    print(f"Expected layer count: {int((window.z_max - window.z_min) / window.layer_height_value)}")

                    # Check if there are any stored layers already
                    if hasattr(window, 'current_layers') and window.current_layers:
                        print(f"Found existing layers: {len(window.current_layers)}")

                        # Analyze first few layers
                        for i in range(min(5, len(window.current_layers))):
                            layer_data = window.current_layers[i]
                            if isinstance(layer_data, dict):
                                z_height = layer_data.get('z_height', 'None')
                                chunk_index = layer_data.get('chunk_index', 'None')
                                print(f"  Layer {i}: Z={z_height}, chunk={chunk_index}")

                        # Check for chunks
                        chunk_indices = set()
                        for layer in window.current_layers:
                            if isinstance(layer, dict) and 'chunk_index' in layer:
                                chunk_indices.add(layer['chunk_index'])

                        if chunk_indices:
                            print(f"Found chunks: {len(chunk_indices)} chunks")
                            for chunk_idx in sorted(chunk_indices):
                                chunk_layers = [l for l in window.current_layers if l.get('chunk_index') == chunk_idx]
                                print(f"  Chunk {chunk_idx}: {len(chunk_layers)} layers")

                        # Analyze last few layers
                        print("Last few layers:")
                        start_idx = max(0, len(window.current_layers) - 5)
                        for i in range(start_idx, len(window.current_layers)):
                            layer_data = window.current_layers[i]
                            if isinstance(layer_data, dict):
                                z_height = layer_data.get('z_height', 'None')
                                chunk_index = layer_data.get('chunk_index', 'None')
                                print(f"  Layer {i}: Z={z_height}, chunk={chunk_index}")

                    else:
                        print("No layers found yet. Starting slicing to analyze...")
                        window.start_slicing()
                        QTimer.singleShot(8000, analyze_after_slicing)
                        return

                except Exception as e:
                    print(f"ERROR during analysis: {e}")
                    import traceback
                    traceback.print_exc()

                app.quit()

            def analyze_after_slicing():
                try:
                    print("\n=== Post-Slicing Analysis ===")
                    if hasattr(window, 'current_layers') and window.current_layers:
                        print(f"Slicing generated: {len(window.current_layers)} layers")

                        # Check for duplication patterns
                        z_heights = []
                        for layer in window.current_layers:
                            if isinstance(layer, dict) and 'z_height' in layer:
                                z_heights.append(layer['z_height'])

                        if z_heights:
                            print(f"Z-height range: {min(z_heights):.3f} to {max(z_heights):.3f}")
                            print(f"Unique Z-heights: {len(set(z_heights))} vs Total layers: {len(z_heights)}")

                            if len(set(z_heights)) != len(z_heights):
                                print("WARNING: Duplicate Z-heights detected!")

                        # Check for chunk multiplication
                        chunk_indices = set()
                        for layer in window.current_layers:
                            if isinstance(layer, dict) and 'chunk_index' in layer:
                                chunk_indices.add(layer['chunk_index'])

                        if chunk_indices:
                            print(f"PROBLEM: Found {len(chunk_indices)} chunks multiplying layers!")
                            for chunk_idx in sorted(chunk_indices):
                                chunk_layers = [l for l in window.current_layers if l.get('chunk_index') == chunk_idx]
                                z_range = [l.get('z_height') for l in chunk_layers if 'z_height' in l]
                                print(f"  Chunk {chunk_idx}: {len(chunk_layers)} layers, Z={min(z_range):.3f}-{max(z_range):.3f}")

                    else:
                        print("ERROR: No layers generated after slicing!")

                except Exception as e:
                    print(f"ERROR in post-analysis: {e}")
                    import traceback
                    traceback.print_exc()

                app.quit()

            # Start analysis
            QTimer.singleShot(500, analyze_slicing_process)
            QTimer.singleShot(20000, app.quit)  # Timeout

            app.exec()

        else:
            print("ERROR - 3dbenchy.stl not found")

    except Exception as e:
        print(f"ERROR: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    debug_gui_benchy()