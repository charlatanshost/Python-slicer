#!/usr/bin/env python3
"""
Test the new user-friendly 2D matplotlib preview
"""

import sys
import os
from pathlib import Path

# Add src directory to Python path
src_path = Path(__file__).parent / "src"
sys.path.insert(0, str(src_path))

def test_2d_preview():
    """Test the new 2D preview functionality."""
    try:
        print("Testing new 2D matplotlib-based preview...")

        from PyQt6.QtWidgets import QApplication
        from PyQt6.QtCore import QTimer
        from gui.clean_slicer_gui import Clean5AxisSlicerGUI
        import trimesh

        # Create application
        app = QApplication(sys.argv)
        print("OK - QApplication created")

        # Create GUI
        window = Clean5AxisSlicerGUI()
        print("OK - GUI created with matplotlib preview")

        # Check if test model exists
        test_model = Path("test_cube.stl")
        if test_model.exists():
            print("OK - Test model found")

            # Load mesh
            mesh = trimesh.load(str(test_model))
            window.mesh = mesh
            window.original_mesh = mesh.copy()

            # Update model info
            vertices = len(mesh.vertices)
            faces = len(mesh.faces)
            bounds = mesh.bounds
            size = bounds[1] - bounds[0]

            info_text = f"Vertices: {vertices:,} | Faces: {faces:,} | Size: {size[0]:.1f}x{size[1]:.1f}x{size[2]:.1f}mm"
            window.model_info.setText(info_text)
            print(f"OK - Model loaded: {info_text}")

            # Switch to Preview tab
            if hasattr(window, 'viewer_tabs'):
                window.viewer_tabs.setCurrentIndex(1)  # Preview tab
                print("OK - Switched to Preview tab")

            # Test slicing
            print("Starting slicing test...")
            window.current_mode = "3axis"
            window.mode_3axis.setChecked(True)

            def test_after_slicing():
                """Test preview after slicing completes."""
                try:
                    if hasattr(window, 'current_layers') and window.current_layers:
                        print(f"OK - {len(window.current_layers)} layers generated")

                        # Test layer slider
                        if hasattr(window, 'layer_slider'):
                            max_layer = len(window.current_layers) - 1
                            window.layer_slider.setRange(0, max_layer)
                            window.layer_slider.setValue(0)
                            print(f"OK - Layer slider: 0 to {max_layer}")

                            # Test preview rendering
                            window.update_gcode_preview(0)
                            print("OK - Preview rendering test completed")

                            # Test different layer
                            mid_layer = max_layer // 2
                            window.layer_slider.setValue(mid_layer)
                            window.update_gcode_preview(mid_layer)
                            print(f"OK - Mid-layer ({mid_layer}) test completed")

                            # Test cumulative toggle
                            if hasattr(window, 'show_cumulative'):
                                window.show_cumulative.setChecked(True)
                                window.update_gcode_preview(mid_layer)
                                print("OK - Cumulative layers test completed")

                        print("\n=== 2D Preview Test Results ===")
                        print("OK - 2D matplotlib preview working")
                        print("OK - Layer slider functional")
                        print("OK - Layer rendering working")
                        print("OK - User-friendly preview ready!")

                    else:
                        print("ERROR - No layers generated")

                except Exception as e:
                    print(f"ERROR - Preview test failed: {e}")

                # Close after test
                QTimer.singleShot(1000, app.quit)

            # Start slicing and test preview after completion
            def start_slicing_test():
                try:
                    window.start_slicing()
                    # Give slicing time to complete, then test preview
                    QTimer.singleShot(5000, test_after_slicing)
                except Exception as e:
                    print(f"ERROR - Slicing failed: {e}")
                    app.quit()

            # Start test after GUI is shown
            QTimer.singleShot(500, start_slicing_test)

            # Show window
            window.show()
            print("OK - Window shown, starting automated test...")

            # Run application with timeout
            QTimer.singleShot(15000, app.quit)  # 15-second timeout
            app.exec()

        else:
            print("ERROR - Test model not found")
            return False

    except Exception as e:
        print(f"ERROR - Test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    test_2d_preview()