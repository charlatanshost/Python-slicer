#!/usr/bin/env python3
"""
Debug Z-height calculations to identify 3D alignment issues
"""

import sys
import os
from pathlib import Path

# Add src directory to Python path
src_path = Path(__file__).parent / "src"
sys.path.insert(0, str(src_path))

def debug_z_heights():
    """Debug Z-height calculations."""
    try:
        print("Debugging Z-height calculations...")

        from PyQt6.QtWidgets import QApplication
        from PyQt6.QtCore import QTimer
        from gui.clean_slicer_gui import Clean5AxisSlicerGUI
        import trimesh

        # Create application
        app = QApplication(sys.argv)
        window = Clean5AxisSlicerGUI()

        # Load test model
        test_model = Path("test_cube.stl")
        if test_model.exists():
            mesh = trimesh.load(str(test_model))
            window.mesh = mesh
            window.original_mesh = mesh.copy()

            print(f"Mesh bounds: {mesh.bounds}")
            print(f"Mesh Z-range: {mesh.bounds[0][2]:.3f} to {mesh.bounds[1][2]:.3f}")

            # Configure for testing
            window.current_mode = "3axis"
            window.mode_3axis.setChecked(True)

            def analyze_layers():
                try:
                    if hasattr(window, 'current_layers') and window.current_layers:
                        print(f"\n=== Analyzing {len(window.current_layers)} layers ===")

                        # Check stored mesh bounds
                        if hasattr(window, 'z_min') and hasattr(window, 'z_max'):
                            print(f"Stored mesh Z-range: {window.z_min:.3f} to {window.z_max:.3f}")

                        if hasattr(window, 'layer_height_value'):
                            print(f"Layer height: {window.layer_height_value}")

                        # Analyze first 10 layers in detail
                        print("\nFirst 10 layers:")
                        for i in range(min(10, len(window.current_layers))):
                            layer_data = window.current_layers[i]

                            # Check what Z-height data is available
                            z_from_data = layer_data.get('z_height')

                            # Calculate what we would use in rendering
                            if hasattr(window, 'z_min') and hasattr(window, 'layer_height_value'):
                                z_calculated = window.z_min + (i * window.layer_height_value)
                            else:
                                z_calculated = i * 0.25

                            print(f"  Layer {i:2d}: data={z_from_data}, calculated={z_calculated:.3f}")

                        # Check last 5 layers
                        print(f"\nLast 5 layers:")
                        start_idx = max(0, len(window.current_layers) - 5)
                        for i in range(start_idx, len(window.current_layers)):
                            layer_data = window.current_layers[i]
                            z_from_data = layer_data.get('z_height')

                            if hasattr(window, 'z_min') and hasattr(window, 'layer_height_value'):
                                z_calculated = window.z_min + (i * window.layer_height_value)
                            else:
                                z_calculated = i * 0.25

                            print(f"  Layer {i:2d}: data={z_from_data}, calculated={z_calculated:.3f}")

                        # Test what happens in 3D rendering
                        print(f"\n=== Testing 3D Rendering Z-Heights ===")

                        # Switch to 3D mode
                        if hasattr(window, 'view_3d'):
                            window.view_3d.setChecked(True)

                        # Test a few layers
                        test_indices = [0, 10, 20, len(window.current_layers)-1]
                        for idx in test_indices:
                            if idx < len(window.current_layers):
                                layer_data = window.current_layers[idx]

                                # Simulate what render_3d_single_layer does
                                z_height = layer_data.get('z_height')
                                if z_height is None:
                                    if hasattr(window, 'mesh') and window.mesh is not None:
                                        bounds = window.mesh.bounds
                                        z_min = bounds[0][2]
                                        layer_height = getattr(window, 'layer_height_value', 0.25)
                                        z_height = z_min + (idx * layer_height)

                                print(f"  3D Render Layer {idx:2d}: Z = {z_height:.3f}")

                        print(f"\n=== Analysis Complete ===")

                except Exception as e:
                    print(f"ERROR analyzing layers: {e}")
                    import traceback
                    traceback.print_exc()

                app.quit()

            # Start slicing and analyze
            def start_analysis():
                try:
                    window.start_slicing()
                    QTimer.singleShot(6000, analyze_layers)  # Wait for slicing to complete
                except Exception as e:
                    print(f"ERROR starting analysis: {e}")
                    app.quit()

            QTimer.singleShot(500, start_analysis)
            QTimer.singleShot(15000, app.quit)  # Timeout

            app.exec()

        else:
            print("ERROR - Test model not found")

    except Exception as e:
        print(f"ERROR: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    debug_z_heights()