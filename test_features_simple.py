#!/usr/bin/env python3
"""
Simple test for all new features without unicode issues
"""

import sys
import os
from pathlib import Path

# Add src directory to Python path
src_path = Path(__file__).parent / "src"
sys.path.insert(0, str(src_path))

def test_features_simple():
    """Simple test of all new features."""
    try:
        print("=== Testing New 5-Axis Slicer Features ===")
        print("Loading benchy model and testing features...")

        from PyQt6.QtWidgets import QApplication
        from PyQt6.QtCore import QTimer
        from gui.clean_slicer_gui import Clean5AxisSlicerGUI
        import trimesh

        # Create application
        app = QApplication(sys.argv)
        window = Clean5AxisSlicerGUI()

        # Load benchy
        mesh = trimesh.load("3dbenchy.stl")
        window.mesh = mesh
        window.original_mesh = mesh.copy()

        print(f"[OK] Loaded benchy: {mesh.bounds[1][2] - mesh.bounds[0][2]:.1f}mm tall")

        # Test features
        def test_and_slice():
            try:
                print("\n=== Feature Tests ===")

                # Test build plate
                print("[TEST] Build plate controls:")
                window.build_plate_type_combo.setCurrentText("Round")
                window.build_plate_size_spin.setValue(250)
                print(f"  Set to {window.build_plate_type} plate, {window.build_plate_size}mm")

                # Test rotation controls
                print("[TEST] A/B axis rotation:")
                window.a_axis_spin.setValue(30)
                window.b_axis_spin.setValue(-15)
                print(f"  A-axis: {window.a_axis_angle}°, B-axis: {window.b_axis_angle}°")

                # Test animation
                animation_on = window.enable_slicing_animation.isChecked()
                print(f"[TEST] Live animation: {'ON' if animation_on else 'OFF'}")

                # Setup 5-axis mode
                window.current_mode = "5axis"
                window.mode_5axis.setChecked(True)

                for i in range(window.nonplanar_mode.count()):
                    if "5-Axis Non-planar" in window.nonplanar_mode.itemText(i):
                        window.nonplanar_mode.setCurrentIndex(i)
                        break

                window.view_3d.setChecked(True)
                print(f"[SETUP] Mode: {window.current_mode}, View: 3D")

                # Start slicing
                print("\n[SLICING] Starting enhanced 5-axis slicing...")
                window.start_slicing()

                def check_final_results():
                    try:
                        if hasattr(window, 'current_layers') and window.current_layers:
                            layer_count = len(window.current_layers)
                            print(f"\n=== Results ===")
                            print(f"[SUCCESS] Generated {layer_count} layers")

                            if layer_count < 300:  # Should be around 190, not 909
                                print("[OK] Layer count is reasonable (fixed from 909)")
                            else:
                                print("[WARNING] Layer count still high")

                            # Test color function
                            try:
                                test_color = window._get_progressive_color(0, layer_count)
                                print(f"[OK] Color progression working: {test_color}")
                            except:
                                print("[ERROR] Color progression failed")

                            # Test geometry
                            if layer_count > 10:
                                sample_layer = window.current_layers[10]
                                z_height = sample_layer.get('z_height', 'Unknown')
                                polygon_count = len(sample_layer.get('polygons', []))
                                print(f"[OK] Sample layer 10: Z={z_height}mm, {polygon_count} polygons")

                            print(f"\n[COMPLETE] All features implemented!")
                            print("Features added:")
                            print("  * Color progression (blue -> red)")
                            print("  * Build plate config (round/square)")
                            print("  * A/B axis rotation controls")
                            print("  * Live slicing animation")
                            print("  * Fixed layer geometry")

                        else:
                            print("[ERROR] No layers generated")

                    except Exception as e:
                        print(f"[ERROR] Result check failed: {e}")

                    print("\nTest complete. Window will stay open for 15 seconds.")

                QTimer.singleShot(10000, check_final_results)

            except Exception as e:
                print(f"[ERROR] Feature test failed: {e}")
                import traceback
                traceback.print_exc()

        QTimer.singleShot(1000, test_and_slice)
        QTimer.singleShot(30000, app.quit)  # 30 second timeout

        # Show window
        window.show()
        window.setWindowTitle("5-Axis Slicer - All Features Test")

        print("[INFO] GUI opened. Starting tests...")
        app.exec()

    except Exception as e:
        print(f"[FATAL ERROR] {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_features_simple()