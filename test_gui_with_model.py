#!/usr/bin/env python3
"""
Test the GUI with automatic model loading and slicing
"""

import sys
import os
from pathlib import Path

# Add src directory to Python path
src_path = Path(__file__).parent / "src"
sys.path.insert(0, str(src_path))

def main():
    """Test GUI with automatic model loading"""
    try:
        from PyQt6.QtWidgets import QApplication
        from PyQt6.QtCore import QTimer
        from gui.clean_slicer_gui import Clean5AxisSlicerGUI
        import trimesh

        print("Starting GUI test with automatic model loading...")

        # Create application
        app = QApplication(sys.argv)

        # Create GUI
        window = Clean5AxisSlicerGUI()

        # Auto-load test model after GUI is shown
        def auto_load_model():
            try:
                # Try to find a test model
                test_model = None
                for model_name in ["3DBenchy.stl", "test_cube.stl"]:
                    model_path = Path(__file__).parent / model_name
                    if model_path.exists():
                        test_model = model_path
                        break

                if test_model:
                    print(f"Auto-loading model: {test_model.name}")

                    # Load mesh
                    mesh = trimesh.load(str(test_model))
                    window.mesh = mesh
                    window.original_mesh = mesh.copy()

                    # Update model info
                    vertices = len(mesh.vertices)
                    faces = len(mesh.faces)
                    bounds = mesh.bounds
                    size = bounds[1] - bounds[0]

                    info_text = f"Vertices: {vertices:,} | Faces: {faces:,} | Size: {size[0]:.1f}×{size[1]:.1f}×{size[2]:.1f}mm"
                    window.model_info.setText(info_text)

                    # Display in Prepare tab
                    if hasattr(window, 'model_plotter') and hasattr(window.model_plotter, 'add_mesh'):
                        try:
                            import pyvista as pv
                            import numpy as np

                            # Clear existing content
                            window.model_plotter.clear()

                            # Re-add build plate
                            window.add_build_plate(window.model_plotter)

                            # Convert trimesh to pyvista
                            if mesh.faces is not None and len(mesh.faces) > 0:
                                faces_with_count = np.column_stack([
                                    np.full(len(mesh.faces), 3),
                                    mesh.faces
                                ]).flatten()
                                pv_mesh = pv.PolyData(mesh.vertices, faces_with_count)
                            else:
                                pv_mesh = pv.wrap(mesh.vertices)

                            # Add the mesh
                            window.model_plotter.add_mesh(pv_mesh, color='lightblue', show_edges=True, opacity=0.9)
                            window.model_plotter.reset_camera()
                            window.model_plotter.camera_position = 'iso'

                            window.log_message(f"Model loaded: {test_model.name}")
                            print(f"Model displayed in Prepare tab")

                        except Exception as e:
                            print(f"Error displaying model: {e}")

                    # Auto-slice after a moment
                    QTimer.singleShot(2000, auto_slice)  # Slice after 2 seconds

                else:
                    print("No test model found for auto-loading")

            except Exception as e:
                print(f"Error auto-loading model: {e}")

        def auto_slice():
            """Automatically start slicing"""
            try:
                if window.mesh:
                    print("Auto-starting slicing...")
                    window.start_slicing()
                else:
                    print("No model loaded for slicing")
            except Exception as e:
                print(f"Error auto-slicing: {e}")

        # Set up auto-load timer
        QTimer.singleShot(1000, auto_load_model)  # Load model after 1 second

        # Show window
        window.show()

        print("GUI launched. Model will auto-load and slice for testing.")
        print("Check the Preview tab after slicing completes to see actual model geometry!")

        # Run application
        sys.exit(app.exec())

    except Exception as e:
        print(f"Error launching GUI: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    main()