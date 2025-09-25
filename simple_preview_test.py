#!/usr/bin/env python3
"""
Simple test of the preview with our fixes
"""

import sys
import os
from pathlib import Path

# Add src directory to Python path
src_path = Path(__file__).parent / "src"
sys.path.insert(0, str(src_path))

# Create a simple GUI to test the fixes
try:
    from PyQt6.QtWidgets import QApplication, QMainWindow, QVBoxLayout, QWidget, QLabel, QPushButton
    from PyQt6.QtCore import QTimer
    import trimesh

    print("Testing simplified preview...")

    app = QApplication(sys.argv)

    # Create a simple window
    window = QMainWindow()
    window.setWindowTitle("Preview Test")
    central = QWidget()
    window.setCentralWidget(central)
    layout = QVBoxLayout(central)

    # Status label
    status = QLabel("Loading...")
    layout.addWidget(status)

    # Load model and test slicing
    def test_slicing():
        try:
            test_model = Path("test_cube.stl")
            if test_model.exists():
                mesh = trimesh.load(str(test_model))
                status.setText(f"Model loaded: {len(mesh.vertices)} vertices, {len(mesh.faces)} faces")

                # Test slicing
                from core.slicer_core import SlicerCore
                from config.config import SlicerConfig

                config = SlicerConfig()
                config.layer_height = 0.25
                config.slicing_mode = "3axis"
                config.nonplanar_mode = "planar"

                slicer = SlicerCore(config)
                layers = slicer.slice_mesh(mesh)

                status.setText(f"Slicing completed: {len(layers)} layers generated\n\nFirst layer has {len(layers[0]['polygons'])} polygons\nToolpaths: {list(layers[0]['toolpaths'].keys())}")

                print(f"SUCCESS: Slicing works! Generated {len(layers)} layers")
                print(f"Layer structure: {list(layers[0].keys()) if layers else 'No layers'}")

            else:
                status.setText("Test model not found")

        except Exception as e:
            status.setText(f"Error: {e}")
            print(f"Error: {e}")

    # Start test after a short delay
    QTimer.singleShot(500, test_slicing)

    # Show window
    window.resize(400, 200)
    window.show()

    print("Window shown. Slicing test will start automatically.")

    # Run for a few seconds then exit
    QTimer.singleShot(3000, app.quit)
    app.exec()

except Exception as e:
    print(f"Test failed: {e}")
    import traceback
    traceback.print_exc()