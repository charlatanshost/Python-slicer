#!/usr/bin/env python3
"""
Test mesh model preview functionality
"""

import sys
import os
from pathlib import Path

# Add src directory to Python path
src_path = Path(__file__).parent / "src"
sys.path.insert(0, str(src_path))

def test_model_preview():
    """Test mesh model preview functionality."""
    try:
        print("=== Testing Model Preview ===")

        from PyQt6.QtWidgets import QApplication
        from PyQt6.QtCore import QTimer
        from gui.clean_slicer_gui import Clean5AxisSlicerGUI
        import trimesh

        # Create application
        app = QApplication(sys.argv)
        window = Clean5AxisSlicerGUI()

        print("GUI initialized")

        def test_model_loading():
            try:
                # Load benchy directly (simulate file dialog)
                print("\n=== Loading Test Model ===")
                mesh = trimesh.load("3dbenchy.stl")
                window.mesh = mesh
                window.original_mesh = mesh.copy()

                # Update model info
                vertices = len(mesh.vertices)
                faces = len(mesh.faces)
                bounds = mesh.bounds
                size = bounds[1] - bounds[0]

                info_text = f"Vertices: {vertices:,} | Faces: {faces:,} | Size: {size[0]:.1f}×{size[1]:.1f}×{size[2]:.1f}mm"
                window.model_info.setText(info_text)
                print(f"Model info: {info_text}")

                # Test model display
                print("\n=== Testing Model Display ===")

                # Check which viewer type is being used
                if hasattr(window, 'use_matplotlib_viewer') and window.use_matplotlib_viewer:
                    print("[INFO] Using matplotlib 3D viewer")
                    viewer_type = "matplotlib"
                elif hasattr(window, 'model_plotter') and hasattr(window.model_plotter, 'add_mesh'):
                    print("[INFO] Using PyVista viewer")
                    viewer_type = "pyvista"
                else:
                    print("[INFO] Using fallback viewer")
                    viewer_type = "fallback"

                # Try to display the model
                try:
                    window.display_model_in_viewer()
                    print(f"[SUCCESS] Model displayed successfully in {viewer_type} viewer")
                    model_preview_working = True
                except Exception as display_error:
                    print(f"[ERROR] Model display failed: {display_error}")
                    model_preview_working = False

                # Test build plate configuration with model viewer
                print("\n=== Testing Build Plate with Model ===")
                window.build_plate_type_combo.setCurrentText("Round")
                window.build_plate_diameter_spin.setValue(220)
                print(f"Set build plate: {window.build_plate_type} {window.build_plate_diameter}mm")

                # Redisplay with new build plate
                try:
                    window.display_model_in_viewer()
                    print("[SUCCESS] Model redisplayed with new build plate")
                    build_plate_update_working = True
                except Exception as e:
                    print(f"[ERROR] Build plate update failed: {e}")
                    build_plate_update_working = False

                # Final results
                print(f"\n=== Model Preview Test Results ===")
                print(f"Viewer type: {viewer_type}")
                print(f"Model preview: {'✓ Working' if model_preview_working else '✗ Failed'}")
                print(f"Build plate update: {'✓ Working' if build_plate_update_working else '✗ Failed'}")

                if hasattr(window, 'model_plotter'):
                    plotter_type = type(window.model_plotter).__name__
                    print(f"Model plotter type: {plotter_type}")

                    if plotter_type == "QLabel":
                        print("[INFO] Model viewer fell back to QLabel - PyVista not available")
                    elif plotter_type == "FigureCanvasQTAgg":
                        print("[INFO] Using matplotlib fallback viewer")
                    else:
                        print("[INFO] Using native PyVista viewer")

                if model_preview_working:
                    print("[SUCCESS] Model preview is working!")
                else:
                    print("[FAILURE] Model preview needs more work")

                app.quit()

            except Exception as e:
                print(f"[ERROR] Model test failed: {e}")
                import traceback
                traceback.print_exc()
                app.quit()

        # Start test after a short delay
        QTimer.singleShot(1000, test_model_loading)
        QTimer.singleShot(15000, app.quit)  # 15 second timeout

        # Show window
        window.show()
        window.setWindowTitle("Model Preview Test")

        app.exec()

    except Exception as e:
        print(f"[FATAL ERROR] {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_model_preview()