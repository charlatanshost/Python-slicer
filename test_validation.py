#!/usr/bin/env python3
"""
Quick validation test for Z=0 confinement and mesh boundary fixes
"""

import sys
import os
from pathlib import Path

# Add src directory to Python path
src_path = Path(__file__).parent / "src"
sys.path.insert(0, str(src_path))

def validate_fixes():
    """Quick validation of implemented fixes."""
    try:
        print("=== Quick Validation Test ===")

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

        mesh_z_min = mesh.bounds[0][2]
        mesh_z_max = mesh.bounds[1][2]
        mesh_x_min = mesh.bounds[0][0]
        mesh_x_max = mesh.bounds[1][0]
        mesh_y_min = mesh.bounds[0][1]
        mesh_y_max = mesh.bounds[1][1]

        print(f"Mesh bounds:")
        print(f"  X: {mesh_x_min:.1f} to {mesh_x_max:.1f}mm")
        print(f"  Y: {mesh_y_min:.1f} to {mesh_y_max:.1f}mm")
        print(f"  Z: {mesh_z_min:.3f} to {mesh_z_max:.3f}mm")

        def quick_test():
            try:
                # Test build plate configuration
                print("\n=== Build Plate Test ===")
                window.build_plate_type_combo.setCurrentText("Square")
                window.build_plate_x_spin.setValue(250)
                window.build_plate_y_spin.setValue(240)
                print(f"Square plate: {window.build_plate_x}x{window.build_plate_y}mm")

                # Setup 5-axis mode
                window.current_mode = "5axis"
                window.mode_5axis.setChecked(True)

                for i in range(window.nonplanar_mode.count()):
                    if "5-Axis Non-planar" in window.nonplanar_mode.itemText(i):
                        window.nonplanar_mode.setCurrentIndex(i)
                        break

                window.view_3d.setChecked(True)
                print("Set to 5-axis non-planar mode")

                # Start slicing
                print("\n=== Starting Slicing ===")
                window.start_slicing()

                def check_validation():
                    try:
                        if hasattr(window, 'current_layers') and window.current_layers:
                            layer_count = len(window.current_layers)
                            print(f"\n=== Validation Results ===")
                            print(f"Generated {layer_count} layers")

                            # Check Z-heights (first 30 layers)
                            below_zero_count = 0
                            outside_mesh_count = 0
                            valid_z_heights = []

                            for i, layer in enumerate(window.current_layers[:30]):
                                z_height = layer.get('z_height')
                                if z_height is not None:
                                    valid_z_heights.append(z_height)

                                    # Check Z=0 violation
                                    if z_height < 0.0:
                                        below_zero_count += 1

                                    # Check mesh boundary violations
                                    if z_height < mesh_z_min - 0.01:
                                        outside_mesh_count += 1

                            if valid_z_heights:
                                min_z = min(valid_z_heights)
                                max_z = max(valid_z_heights)
                                print(f"Z-height range (first 30): {min_z:.3f} to {max_z:.3f}mm")

                            # Results
                            print(f"\n=== Fix Validation ===")
                            print(f"Z=0 violations: {below_zero_count}/30 (should be 0)")
                            print(f"Below mesh violations: {outside_mesh_count}/30 (should be 0)")

                            if below_zero_count == 0:
                                print("[SUCCESS] Z=0 confinement working!")
                            else:
                                print("[FAILURE] Still have layers below Z=0")

                            if outside_mesh_count == 0:
                                print("[SUCCESS] Mesh boundary confinement working!")
                            else:
                                print("[FAILURE] Still have layers below mesh")

                            # Check polygon confinement for a few layers
                            print(f"\n=== Polygon Boundary Check ===")
                            confined_polygons = 0
                            total_polygons = 0

                            for layer_idx in [5, 10, 15]:  # Check specific layers
                                if layer_idx < len(window.current_layers):
                                    layer = window.current_layers[layer_idx]
                                    if 'polygons' in layer and layer['polygons']:
                                        for polygon in layer['polygons'][:3]:  # Check first 3 polygons
                                            total_polygons += 1
                                            if hasattr(polygon, 'exterior'):
                                                coords = list(polygon.exterior.coords)
                                                if coords:
                                                    x_coords = [c[0] for c in coords]
                                                    y_coords = [c[1] for c in coords]

                                                    # Check if well confined (with tolerance)
                                                    tolerance = 2.0  # mm
                                                    x_ok = (min(x_coords) >= mesh_x_min - tolerance and
                                                           max(x_coords) <= mesh_x_max + tolerance)
                                                    y_ok = (min(y_coords) >= mesh_y_min - tolerance and
                                                           max(y_coords) <= mesh_y_max + tolerance)

                                                    if x_ok and y_ok:
                                                        confined_polygons += 1

                            if total_polygons > 0:
                                confinement_rate = confined_polygons / total_polygons
                                print(f"Well-confined polygons: {confined_polygons}/{total_polygons} ({confinement_rate:.1%})")

                                if confinement_rate >= 0.8:
                                    print("[SUCCESS] Most polygons well-confined!")
                                elif confinement_rate >= 0.5:
                                    print("[PARTIAL] Some improvement in polygon confinement")
                                else:
                                    print("[NEEDS WORK] Polygon confinement still needs work")

                            print(f"\n=== Summary ===")
                            z_ok = below_zero_count == 0
                            mesh_ok = outside_mesh_count == 0
                            poly_ok = (confined_polygons / max(total_polygons, 1)) >= 0.8

                            print(f"Z=0 confinement: {'✓' if z_ok else '✗'}")
                            print(f"Mesh boundary confinement: {'✓' if mesh_ok else '✗'}")
                            print(f"Polygon confinement: {'✓' if poly_ok else '✗'}")

                        else:
                            print("[ERROR] No layers generated")

                        app.quit()

                    except Exception as e:
                        print(f"[ERROR] Validation failed: {e}")
                        import traceback
                        traceback.print_exc()
                        app.quit()

                QTimer.singleShot(8000, check_validation)  # Wait 8 seconds for slicing

            except Exception as e:
                print(f"[ERROR] Test setup failed: {e}")
                import traceback
                traceback.print_exc()
                app.quit()

        QTimer.singleShot(1000, quick_test)
        QTimer.singleShot(15000, app.quit)  # 15 second max

        # Show window
        window.show()
        window.setWindowTitle("Validation Test")

        app.exec()

    except Exception as e:
        print(f"[FATAL ERROR] {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    validate_fixes()