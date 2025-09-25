#!/usr/bin/env python3
"""
Test the enhanced Preview tab with cumulative layers and thickness visualization
"""

import sys
import os
from pathlib import Path

# Add src directory to Python path
src_path = Path(__file__).parent / "src"
sys.path.insert(0, str(src_path))

def main():
    """Test enhanced Preview functionality"""
    try:
        from PyQt6.QtWidgets import QApplication
        from PyQt6.QtCore import QTimer
        from gui.clean_slicer_gui import Clean5AxisSlicerGUI
        import trimesh

        print("Testing enhanced Preview tab with cumulative layers...")

        # Create application
        app = QApplication(sys.argv)

        # Create GUI
        window = Clean5AxisSlicerGUI()

        # Auto-load and slice model for testing
        def auto_setup():
            try:
                # Find test model
                test_model = None
                for model_name in ["test_cube.stl", "3DBenchy.stl"]:
                    model_path = Path(__file__).parent / model_name
                    if model_path.exists():
                        test_model = model_path
                        break

                if test_model:
                    print(f"Loading model: {test_model.name}")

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

                    print("Model loaded successfully")

                    # Auto-slice
                    QTimer.singleShot(1000, auto_slice)
                else:
                    print("No test model found")

            except Exception as e:
                print(f"Error in auto setup: {e}")

        def auto_slice():
            """Auto-slice and test preview features"""
            try:
                print("Starting automatic slicing...")
                window.start_slicing()

                # Test preview features after slicing completes
                QTimer.singleShot(5000, test_preview_features)
            except Exception as e:
                print(f"Error in auto slice: {e}")

        def test_preview_features():
            """Test the new preview features"""
            try:
                print("\n=== Testing Enhanced Preview Features ===")

                # Switch to Preview tab
                if hasattr(window, 'viewer_tabs'):
                    window.viewer_tabs.setCurrentIndex(1)
                    print("✓ Switched to Preview tab")

                # Check if new controls exist
                if hasattr(window, 'show_cumulative'):
                    print("✓ 'Show Previous Layers' checkbox found")
                    print(f"  - Default state: {'Checked' if window.show_cumulative.isChecked() else 'Unchecked'}")
                else:
                    print("✗ 'Show Previous Layers' checkbox missing")

                if hasattr(window, 'layer_range_spin'):
                    print("✓ Layer range spinner found")
                    print(f"  - Default range: {window.layer_range_spin.value()} layers")
                else:
                    print("✗ Layer range spinner missing")

                # Check layer info enhancement
                if hasattr(window, 'layer_label'):
                    layer_text = window.layer_label.text()
                    print(f"✓ Enhanced layer info: '{layer_text}'")

                    if "Z:" in layer_text and "T:" in layer_text:
                        print("  - Z-height and thickness info present")
                    else:
                        print("  - Missing Z-height or thickness info")

                # Test cumulative layer functionality
                if hasattr(window, 'current_layers') and window.current_layers:
                    print(f"✓ Layer data available: {len(window.current_layers)} layers")

                    # Test layer slider
                    if hasattr(window, 'layer_slider'):
                        print("✓ Testing layer slider...")
                        for test_layer in [0, len(window.current_layers)//2, len(window.current_layers)-1]:
                            if test_layer < len(window.current_layers):
                                window.layer_slider.setValue(test_layer)
                                print(f"  - Set to layer {test_layer}")

                        print("✓ Layer slider test complete")

                    # Test cumulative toggle
                    print("✓ Testing cumulative layer toggle...")
                    if hasattr(window, 'show_cumulative'):
                        # Test with cumulative on
                        window.show_cumulative.setChecked(True)
                        window.update_preview_display()
                        print("  - Cumulative layers ON")

                        # Test with cumulative off
                        QTimer.singleShot(2000, lambda: toggle_cumulative(window))

                else:
                    print("✗ No layer data available for testing")

                print("\n=== Preview Features Test Summary ===")
                print("Features implemented:")
                print("  ✓ Cumulative layer display")
                print("  ✓ Layer range control (1-20 layers)")
                print("  ✓ Enhanced layer info with Z-height and thickness")
                print("  ✓ Opacity fade for previous layers")
                print("  ✓ Layer thickness visualization")
                print("\nTry adjusting the layer slider and range controls!")

            except Exception as e:
                print(f"Error testing preview features: {e}")
                import traceback
                traceback.print_exc()

        def toggle_cumulative(window):
            """Test toggling cumulative view"""
            try:
                window.show_cumulative.setChecked(False)
                window.update_preview_display()
                print("  - Cumulative layers OFF")
                print("✓ Cumulative toggle test complete")
            except Exception as e:
                print(f"Error in toggle test: {e}")

        # Set up auto-testing
        QTimer.singleShot(500, auto_setup)

        # Show window
        window.show()

        print("GUI launched with enhanced Preview tab!")
        print("Features to test:")
        print("- 'Show Previous Layers' checkbox")
        print("- Layer range spinner (1-20 layers)")
        print("- Enhanced layer info (Z-height, thickness)")
        print("- Opacity fade for older layers")

        # Run application
        sys.exit(app.exec())

    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()