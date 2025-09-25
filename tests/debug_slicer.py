#!/usr/bin/env python3
"""
Debug version of the slicer to isolate file loading issues
"""

import sys
import os
import numpy as np
import trimesh
import pyvista as pv
from PyQt6.QtWidgets import (QApplication, QMainWindow, QPushButton, QVBoxLayout,
                            QWidget, QFileDialog, QStatusBar, QProgressBar, QMessageBox,
                            QHBoxLayout, QTextEdit)
from PyQt6.QtCore import QThread, pyqtSignal, Qt
from pyvistaqt import QtInteractor


class DebugModelLoader(QThread):
    progress = pyqtSignal(str)
    finished = pyqtSignal(object)
    error = pyqtSignal(str)

    def __init__(self, file_path):
        super().__init__()
        self.file_path = file_path

    def run(self):
        try:
            self.progress.emit(f"Loading: {self.file_path}")
            print(f"Debug: Loading file {self.file_path}")

            # Check file exists
            if not os.path.exists(self.file_path):
                self.error.emit("File does not exist")
                return

            # Load with trimesh
            print("Debug: Calling trimesh.load...")
            mesh = trimesh.load(self.file_path, force='mesh')
            print(f"Debug: Loaded mesh type: {type(mesh)}")

            # Handle Scene objects
            if isinstance(mesh, trimesh.Scene):
                print("Debug: Got Scene object, extracting mesh...")
                geometries = [geom for geom in mesh.geometry.values()
                             if isinstance(geom, trimesh.Trimesh)]
                if not geometries:
                    self.error.emit("No valid meshes in scene")
                    return
                mesh = geometries[0]
                print(f"Debug: Extracted mesh with {len(mesh.vertices)} vertices")

            # Validate mesh
            if not hasattr(mesh, 'vertices') or len(mesh.vertices) == 0:
                self.error.emit("Empty mesh")
                return

            print(f"Debug: Final mesh - vertices: {len(mesh.vertices)}, faces: {len(mesh.faces)}")
            self.finished.emit(mesh)

        except Exception as e:
            import traceback
            error_msg = f"Loading error: {str(e)}\n{traceback.format_exc()}"
            print(f"Debug: {error_msg}")
            self.error.emit(error_msg)


class DebugSlicer(QMainWindow):
    def __init__(self):
        super().__init__()
        self.mesh = None
        self.setWindowTitle("Debug Slicer - File Loading Test")
        self.setGeometry(100, 100, 1000, 700)

        self.init_ui()

    def init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        layout = QHBoxLayout()

        # Left panel with controls
        left_panel = QWidget()
        left_panel.setMaximumWidth(300)
        left_layout = QVBoxLayout()

        # Load button
        self.load_button = QPushButton("Load Model")
        self.load_button.clicked.connect(self.load_model)
        left_layout.addWidget(self.load_button)

        # Debug output
        self.debug_text = QTextEdit()
        self.debug_text.setMaximumHeight(200)
        left_layout.addWidget(self.debug_text)

        left_panel.setLayout(left_layout)
        layout.addWidget(left_panel)

        # Right panel with 3D viewer
        try:
            self.plotter = QtInteractor(self)
            self.plotter.set_background('white')
            layout.addWidget(self.plotter.interactor)
            self.debug_log("3D viewer initialized successfully")
        except Exception as e:
            self.debug_log(f"3D viewer init error: {e}")
            import traceback
            self.debug_log(traceback.format_exc())

        central_widget.setLayout(layout)

        # Status bar
        self.status_bar = QStatusBar()
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        self.status_bar.addPermanentWidget(self.progress_bar)
        self.setStatusBar(self.status_bar)

        # Setup initial scene
        self.setup_scene()

        self.show()

    def debug_log(self, message):
        """Add debug message to text area"""
        self.debug_text.append(message)
        print(f"Debug: {message}")

    def setup_scene(self):
        """Setup basic 3D scene"""
        try:
            self.plotter.clear()
            self.plotter.show_grid()
            self.plotter.camera_position = 'iso'
            self.debug_log("Scene setup completed")
        except Exception as e:
            self.debug_log(f"Scene setup error: {e}")

    def load_model(self):
        """Load and display a model"""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Open 3D Model",
            "",
            "3D Model Files (*.stl *.obj *.3mf *.ply);;All Files (*)"
        )

        if file_path:
            self.debug_log(f"Selected file: {file_path}")

            # Disable button during loading
            self.load_button.setEnabled(False)
            self.progress_bar.setVisible(True)
            self.progress_bar.setRange(0, 0)

            # Start loader thread
            self.loader = DebugModelLoader(file_path)
            self.loader.progress.connect(self.on_progress)
            self.loader.finished.connect(self.on_loaded)
            self.loader.error.connect(self.on_error)
            self.loader.start()

    def on_progress(self, message):
        """Handle progress updates"""
        self.debug_log(f"Progress: {message}")
        self.status_bar.showMessage(message)

    def on_error(self, error):
        """Handle loading errors"""
        self.debug_log(f"ERROR: {error}")
        self.progress_bar.setVisible(False)
        self.load_button.setEnabled(True)
        self.status_bar.showMessage("Error")
        QMessageBox.critical(self, "Loading Error", error)

    def on_loaded(self, mesh):
        """Handle successful loading"""
        self.debug_log(f"Loaded mesh: {len(mesh.vertices)} vertices, {len(mesh.faces)} faces")
        self.mesh = mesh
        self.render_mesh(mesh)

        self.progress_bar.setVisible(False)
        self.load_button.setEnabled(True)
        self.status_bar.showMessage("Model loaded successfully")

    def render_mesh(self, mesh):
        """Render the mesh in 3D viewer"""
        try:
            self.debug_log("Starting mesh rendering...")

            # Get mesh data
            vertices = mesh.vertices
            faces = mesh.faces

            self.debug_log(f"Mesh data - vertices: {vertices.shape}, faces: {faces.shape}")

            # Method 1: Try direct PyVista conversion
            try:
                self.debug_log("Trying pv.wrap method...")
                pv_mesh = pv.wrap(mesh)
                self.debug_log("pv.wrap successful")
            except Exception as e:
                self.debug_log(f"pv.wrap failed: {e}, trying manual conversion...")

                # Method 2: Manual conversion
                if faces.shape[1] == 3:  # Triangular faces
                    # Create faces array: [3, v0, v1, v2, 3, v0, v1, v2, ...]
                    pv_faces = np.column_stack([np.full(len(faces), 3), faces]).flatten()
                    pv_mesh = pv.PolyData(vertices, pv_faces)
                    self.debug_log("Manual triangular conversion successful")
                else:
                    raise Exception(f"Unsupported face shape: {faces.shape}")

            # Clear previous model
            try:
                self.plotter.remove_actor('model')
            except:
                pass

            # Add to scene
            self.debug_log("Adding mesh to scene...")
            self.plotter.add_mesh(pv_mesh, color='lightblue', name='model')

            # Reset camera
            self.debug_log("Resetting camera...")
            self.plotter.reset_camera()

            # Show grid
            self.plotter.show_grid()

            self.debug_log("Mesh rendering completed successfully!")

        except Exception as e:
            import traceback
            error_msg = f"Rendering error: {str(e)}\n{traceback.format_exc()}"
            self.debug_log(error_msg)
            QMessageBox.critical(self, "Rendering Error", str(e))


def main():
    app = QApplication(sys.argv)

    # Check dependencies
    try:
        import trimesh
        import pyvista
        import pyvistaqt
        print("All dependencies available")
    except ImportError as e:
        QMessageBox.critical(None, "Missing Dependencies", f"Required library: {e}")
        return

    window = DebugSlicer()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()