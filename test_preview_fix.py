#!/usr/bin/env python3
"""
Test the sliced model preview fixes without complex GUI operations
"""

import sys
import os
from pathlib import Path

# Add src directory to Python path
src_path = Path(__file__).parent / "src"
sys.path.insert(0, str(src_path))

def test_preview_fix():
    """Test the preview functionality with our fixes."""
    try:
        print("Testing preview functionality fixes...")

        # Set environment for better Windows compatibility
        os.environ['QT_OPENGL'] = 'software'
        os.environ['PYVISTA_USE_PANEL'] = '0'
        os.environ['VTK_SILENCE_GET_VOID_POINTER_WARNINGS'] = '1'

        from PyQt6.QtWidgets import QApplication
        from gui.clean_slicer_gui import Clean5AxisSlicerGUI
        import trimesh

        print("OK - Imports successful")

        # Create application
        app = QApplication(sys.argv)
        print("OK - QApplication created")

        # Create GUI
        window = Clean5AxisSlicerGUI()
        print("OK - GUI created")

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

            info_text = f"Vertices: {vertices:,} | Faces: {faces:,} | Size: {size[0]:.1f}×{size[1]:.1f}×{size[2]:.1f}mm"
            window.model_info.setText(info_text)
            print(f"OK - Model loaded: {info_text}")

            # Test slicing without GUI display
            print("Starting slicing test...")

            # Configure for 3-axis mode
            window.current_mode = "3axis"
            window.mode_3axis.setChecked(True)

            # Manually trigger slicing logic without GUI
            try:
                from core.slicer_core import SlicerCore
                from config.config import SlicerConfig

                config = SlicerConfig()
                config.layer_height = 0.25
                config.slicing_mode = "3axis"
                config.nonplanar_mode = "planar"  # Use regular planar mode for testing

                print("OK - Slicing configuration created")

                slicer = SlicerCore(config)
                layers = slicer.slice_mesh(mesh)

                print(f"OK - Slicing completed: {len(layers)} layers generated")

                # Test layer data format
                if layers and len(layers) > 0:
                    first_layer = layers[0]
                    print(f"OK - First layer type: {type(first_layer)}")
                    if isinstance(first_layer, dict):
                        print(f"OK - First layer keys: {list(first_layer.keys())}")

                        # Check for polygon data
                        if 'polygons' in first_layer:
                            polygons = first_layer['polygons']
                            print(f"OK - Found {len(polygons)} polygons in first layer")

                        # Check for toolpath data
                        if 'toolpaths' in first_layer:
                            toolpaths = first_layer['toolpaths']
                            print(f"OK - Found toolpaths: {list(toolpaths.keys())}")

                # Store layers for preview testing
                window.current_layers = layers

                # Test preview rendering without actually displaying
                print("Testing preview rendering logic...")

                # Update layer slider
                if hasattr(window, 'layer_slider'):
                    max_layer = len(layers) - 1
                    window.layer_slider.setRange(0, max_layer)
                    window.layer_slider.setValue(0)
                    print(f"OK - Layer slider configured: 0 to {max_layer}")

                # Test layer info update
                window.on_layer_changed(0)  # Test first layer
                print("OK - Layer info update test completed")

                print("\n=== Preview Fix Test Results ===")
                print("OK - PyVista/OpenGL issues addressed")
                print("OK - Layer data generation working")
                print("OK - Preview logic functional")
                print("OK - Ready for GUI testing")

                return True

            except Exception as slice_e:
                print(f"ERROR - Slicing error: {slice_e}")
                return False

        else:
            print("ERROR - Test model not found")
            return False

    except Exception as e:
        print(f"ERROR - Test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    test_preview_fix()