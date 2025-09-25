import sys
import numpy as np
import trimesh
import pyvista as pv
from PyQt6.QtWidgets import (QApplication, QMainWindow, QPushButton, QVBoxLayout,
                            QWidget, QFileDialog, QStatusBar, QProgressBar, QMessageBox,
                            QHBoxLayout, QTabWidget, QLabel, QSpinBox, QDoubleSpinBox,
                            QGroupBox, QFormLayout, QCheckBox, QComboBox)
from PyQt6.QtCore import QThread, pyqtSignal, Qt
from pyvistaqt import QtInteractor


class ModelLoaderThread(QThread):
    progress = pyqtSignal(str)
    finished = pyqtSignal(object)
    error = pyqtSignal(str)

    def __init__(self, file_path):
        super().__init__()
        self.file_path = file_path

    def run(self):
        try:
            self.progress.emit("Loading model...")

            # Check if file exists and has valid extension
            import os
            if not os.path.exists(self.file_path):
                self.error.emit("Error: File does not exist")
                return

            # Try different loading approaches based on file extension
            file_ext = os.path.splitext(self.file_path)[1].lower()

            if file_ext == '.stl':
                # Special handling for STL files
                try:
                    mesh = trimesh.load_mesh(self.file_path)
                except:
                    # Fallback to generic loader
                    mesh = trimesh.load(self.file_path, force='mesh')
            else:
                # Use generic loader for other formats
                mesh = trimesh.load(self.file_path, force='mesh')

            # Handle multiple meshes (e.g., from OBJ or 3MF)
            if isinstance(mesh, trimesh.Scene):
                # Extract the first mesh from scene
                geometries = [geom for geom in mesh.geometry.values()
                             if isinstance(geom, trimesh.Trimesh)]
                if not geometries:
                    self.error.emit("Error: No valid meshes found in file")
                    return
                mesh = geometries[0]  # Use first mesh
                if len(geometries) > 1:
                    self.progress.emit(f"Note: Using first of {len(geometries)} meshes found")

            # Validate mesh
            if not hasattr(mesh, 'vertices') or len(mesh.vertices) == 0:
                self.error.emit("Error: Empty mesh - no vertices found")
                return

            if not hasattr(mesh, 'faces') or len(mesh.faces) == 0:
                self.error.emit("Error: No faces found - not a valid 3D mesh")
                return

            # Check for valid mesh properties
            try:
                _ = mesh.is_valid
                _ = mesh.is_watertight
            except Exception as e:
                self.progress.emit(f"Warning: Could not validate mesh properties: {str(e)}")

            # Attempt repairs if needed
            try:
                if hasattr(mesh, 'is_watertight') and not mesh.is_watertight:
                    self.progress.emit("Repairing mesh...")
                    try:
                        mesh.fill_holes()
                        mesh.remove_duplicate_faces()
                        mesh.remove_degenerate_faces()
                    except Exception as repair_error:
                        self.progress.emit(f"Warning: Partial repair only: {str(repair_error)}")
            except:
                pass  # Continue even if repair fails

            self.progress.emit("Processing complete")
            self.finished.emit(mesh)

        except Exception as e:
            self.error.emit(f"Error loading model: {str(e)}\nFile: {self.file_path}")


class SlicerWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.mesh = None
        self.build_volume = np.array([250, 210, 210])  # Prusa MK3S-like build volume
        self.init_ui()

    def init_ui(self):
        self.setWindowTitle("Python Slicer - Clean Model Loading")
        self.setGeometry(100, 100, 1400, 900)

        # Create central widget with horizontal layout
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout()

        # Left panel for settings and controls
        left_panel = self.create_left_panel()
        main_layout.addWidget(left_panel, 0)

        # Right panel for 3D viewport
        right_panel = self.create_right_panel()
        main_layout.addWidget(right_panel, 1)

        central_widget.setLayout(main_layout)

        # Status bar with progress bar
        self.status_bar = QStatusBar()
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        self.status_bar.addPermanentWidget(self.progress_bar)
        self.setStatusBar(self.status_bar)

        # Initial setup
        self.setup_scene()
        self.show()

    def create_left_panel(self):
        """Create left panel with settings and controls"""
        panel = QWidget()
        panel.setMaximumWidth(350)
        panel.setMinimumWidth(300)
        layout = QVBoxLayout()

        # Load button
        self.load_button = QPushButton("Load 3D Model")
        self.load_button.clicked.connect(self.load_model)
        layout.addWidget(self.load_button)

        # Settings tabs
        tabs = QTabWidget()

        # Printer Settings Tab
        printer_tab = self.create_printer_settings()
        tabs.addTab(printer_tab, "Printer")

        # Print Settings Tab
        print_tab = self.create_print_settings()
        tabs.addTab(print_tab, "Print")

        # Advanced Settings Tab
        advanced_tab = self.create_advanced_settings()
        tabs.addTab(advanced_tab, "Advanced")

        layout.addWidget(tabs)
        layout.addStretch()

        panel.setLayout(layout)
        return panel

    def create_right_panel(self):
        """Create right panel with 3D viewport"""
        panel = QWidget()
        layout = QVBoxLayout()

        # 3D viewport
        self.plotter = QtInteractor(self)
        self.plotter.set_background('white')
        layout.addWidget(self.plotter.interactor)

        panel.setLayout(layout)
        return panel

    def create_printer_settings(self):
        """Create printer settings tab"""
        widget = QWidget()
        layout = QVBoxLayout()

        # Build Volume Group
        build_group = QGroupBox("Build Volume (mm)")
        build_layout = QFormLayout()

        self.build_x = QSpinBox()
        self.build_x.setRange(50, 500)
        self.build_x.setValue(int(self.build_volume[0]))
        self.build_x.valueChanged.connect(self.update_build_volume)
        build_layout.addRow("Width (X):", self.build_x)

        self.build_y = QSpinBox()
        self.build_y.setRange(50, 500)
        self.build_y.setValue(int(self.build_volume[1]))
        self.build_y.valueChanged.connect(self.update_build_volume)
        build_layout.addRow("Depth (Y):", self.build_y)

        self.build_z = QSpinBox()
        self.build_z.setRange(50, 500)
        self.build_z.setValue(int(self.build_volume[2]))
        self.build_z.valueChanged.connect(self.update_build_volume)
        build_layout.addRow("Height (Z):", self.build_z)

        build_group.setLayout(build_layout)
        layout.addWidget(build_group)

        # Printer Type
        printer_group = QGroupBox("Printer Type")
        printer_layout = QFormLayout()

        self.printer_type = QComboBox()
        self.printer_type.addItems(["Prusa MK3S", "Ender 3", "Bambu X1", "Custom"])
        self.printer_type.currentTextChanged.connect(self.update_printer_preset)
        printer_layout.addRow("Preset:", self.printer_type)

        printer_group.setLayout(printer_layout)
        layout.addWidget(printer_group)

        layout.addStretch()
        widget.setLayout(layout)
        return widget

    def create_print_settings(self):
        """Create print settings tab"""
        widget = QWidget()
        layout = QVBoxLayout()

        # Layer Settings Group
        layer_group = QGroupBox("Layer Settings")
        layer_layout = QFormLayout()

        self.layer_height = QDoubleSpinBox()
        self.layer_height.setRange(0.05, 0.5)
        self.layer_height.setValue(0.2)
        self.layer_height.setSingleStep(0.05)
        self.layer_height.setSuffix(" mm")
        layer_layout.addRow("Layer Height:", self.layer_height)

        self.first_layer_height = QDoubleSpinBox()
        self.first_layer_height.setRange(0.1, 1.0)
        self.first_layer_height.setValue(0.3)
        self.first_layer_height.setSingleStep(0.05)
        self.first_layer_height.setSuffix(" mm")
        layer_layout.addRow("First Layer:", self.first_layer_height)

        layer_group.setLayout(layer_layout)
        layout.addWidget(layer_group)

        # Speed Settings Group
        speed_group = QGroupBox("Speed Settings")
        speed_layout = QFormLayout()

        self.print_speed = QSpinBox()
        self.print_speed.setRange(10, 200)
        self.print_speed.setValue(60)
        self.print_speed.setSuffix(" mm/s")
        speed_layout.addRow("Print Speed:", self.print_speed)

        self.travel_speed = QSpinBox()
        self.travel_speed.setRange(50, 300)
        self.travel_speed.setValue(150)
        self.travel_speed.setSuffix(" mm/s")
        speed_layout.addRow("Travel Speed:", self.travel_speed)

        speed_group.setLayout(speed_layout)
        layout.addWidget(speed_group)

        layout.addStretch()
        widget.setLayout(layout)
        return widget

    def create_advanced_settings(self):
        """Create advanced settings tab"""
        widget = QWidget()
        layout = QVBoxLayout()

        # Mesh Processing Group
        mesh_group = QGroupBox("Mesh Processing")
        mesh_layout = QVBoxLayout()

        self.auto_repair = QCheckBox("Auto-repair meshes")
        self.auto_repair.setChecked(True)
        mesh_layout.addWidget(self.auto_repair)

        self.auto_center = QCheckBox("Auto-center models")
        self.auto_center.setChecked(True)
        mesh_layout.addWidget(self.auto_center)

        self.auto_scale = QCheckBox("Auto-scale oversized models")
        self.auto_scale.setChecked(True)
        mesh_layout.addWidget(self.auto_scale)

        mesh_group.setLayout(mesh_layout)
        layout.addWidget(mesh_group)

        # Rendering Group
        render_group = QGroupBox("3D Rendering")
        render_layout = QVBoxLayout()

        self.show_wireframe = QCheckBox("Show wireframe")
        self.show_wireframe.stateChanged.connect(self.update_rendering)
        render_layout.addWidget(self.show_wireframe)

        self.show_normals = QCheckBox("Show face normals")
        self.show_normals.stateChanged.connect(self.update_rendering)
        render_layout.addWidget(self.show_normals)

        render_group.setLayout(render_layout)
        layout.addWidget(render_group)

        layout.addStretch()
        widget.setLayout(layout)
        return widget

    def update_build_volume(self):
        """Update build volume when settings change"""
        self.build_volume = np.array([
            self.build_x.value(),
            self.build_y.value(),
            self.build_z.value()
        ])
        self.setup_scene()

    def update_printer_preset(self, preset_name):
        """Update settings based on printer preset"""
        presets = {
            "Prusa MK3S": [250, 210, 210],
            "Ender 3": [220, 220, 250],
            "Bambu X1": [256, 256, 256],
            "Custom": [250, 210, 210]
        }

        if preset_name in presets:
            volume = presets[preset_name]
            self.build_x.setValue(volume[0])
            self.build_y.setValue(volume[1])
            self.build_z.setValue(volume[2])

    def update_rendering(self):
        """Update 3D rendering options"""
        if hasattr(self, 'mesh') and self.mesh is not None:
            self.render_model(self.mesh)

    def setup_scene(self):
        """Setup the initial 3D scene with build plate"""
        self.plotter.clear()

        # Add build plate
        bed = pv.Plane(center=(0, 0, 0), direction=(0, 0, 1),
                      i_size=self.build_volume[0], j_size=self.build_volume[1])
        self.plotter.add_mesh(bed, color='lightgray', opacity=0.3, name='build_plate')

        # Add grid
        self.plotter.show_grid()

        # Set camera position
        self.plotter.camera_position = 'iso'
        self.plotter.reset_camera()

    def load_model(self):
        """Load a 3D model file"""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Open 3D Model",
            "",
            "3D Model Files (*.stl *.obj *.3mf *.ply);;STL Files (*.stl);;OBJ Files (*.obj);;All Files (*)"
        )

        if file_path:
            # Disable load button during loading
            self.load_button.setEnabled(False)
            self.progress_bar.setVisible(True)
            self.progress_bar.setRange(0, 0)  # Indeterminate progress

            # Start loading thread
            self.loader_thread = ModelLoaderThread(file_path)
            self.loader_thread.progress.connect(self.show_progress)
            self.loader_thread.finished.connect(self.on_model_loaded)
            self.loader_thread.error.connect(self.on_loading_error)
            self.loader_thread.start()

    def show_progress(self, message):
        """Update status bar with progress message"""
        self.status_bar.showMessage(message)

    def on_loading_error(self, error_message):
        """Handle loading errors"""
        self.progress_bar.setVisible(False)
        self.load_button.setEnabled(True)
        self.status_bar.showMessage("Ready")

        QMessageBox.critical(self, "Loading Error", error_message)

    def on_model_loaded(self, mesh):
        """Handle successful model loading"""
        self.mesh = mesh
        processed_mesh = self.process_mesh(mesh)
        self.render_model(processed_mesh)

        # Update UI
        self.progress_bar.setVisible(False)
        self.load_button.setEnabled(True)

        # Show model info
        bounds = processed_mesh.bounds
        size = bounds[1] - bounds[0]
        volume = processed_mesh.volume if hasattr(processed_mesh, 'volume') else 0

        info_text = f"Model loaded - Size: {size[0]:.1f}×{size[1]:.1f}×{size[2]:.1f}mm, Volume: {volume:.2f}mm³"
        self.status_bar.showMessage(info_text)

    def process_mesh(self, mesh):
        """Process and normalize the mesh for the build plate"""
        # Ensure mesh is triangulated
        if not mesh.is_triangulated:
            mesh = mesh.triangulate()

        # Get bounding box
        bounds = mesh.bounds
        size = bounds[1] - bounds[0]

        # Scale if too large for build volume
        max_scale = min(self.build_volume / size)
        if max_scale < 1.0:
            mesh.apply_scale(max_scale)
            bounds = mesh.bounds

        # Center on build plate (X/Y center, Z=0)
        centroid = mesh.centroid

        # Move to Z=0 (place on build plate)
        mesh.apply_translation([0, 0, -bounds[0][2]])

        # Center X and Y
        mesh.apply_translation([-centroid[0], -centroid[1], 0])

        return mesh

    def render_model(self, mesh):
        """Render the processed mesh in the 3D viewport"""
        try:
            # Convert Trimesh to PyVista mesh
            vertices = mesh.vertices
            faces = mesh.faces

            # Validate data
            if len(vertices) == 0 or len(faces) == 0:
                self.status_bar.showMessage("Error: Empty mesh data")
                return

            # Create PyVista mesh with proper face format
            # PyVista expects faces as [n_points, point1, point2, ..., pointn]
            pv_faces = []
            for face in faces:
                pv_faces.extend([len(face)] + face.tolist())
            pv_faces = np.array(pv_faces)

            pv_mesh = pv.PolyData(vertices, pv_faces)

            # Remove previous model if it exists
            try:
                if hasattr(self.plotter, 'renderer') and 'model' in [actor.name for actor in self.plotter.renderer.actors if hasattr(actor, 'name')]:
                    self.plotter.remove_actor('model')
            except:
                pass

            # Add model to scene with rendering options
            show_wireframe = hasattr(self, 'show_wireframe') and self.show_wireframe.isChecked()
            self.plotter.add_mesh(pv_mesh, color='lightblue',
                                 show_edges=show_wireframe,
                                 lighting=True, name='model')

            # Update camera to show the model
            self.plotter.reset_camera()

        except Exception as e:
            error_msg = f"Error rendering model: {str(e)}"
            self.status_bar.showMessage(error_msg)
            QMessageBox.warning(self, "Rendering Error", error_msg)


def main():
    app = QApplication(sys.argv)

    # Check if required libraries are available
    try:
        import trimesh
        import pyvista
        import pyvistaqt
    except ImportError as e:
        QMessageBox.critical(None, "Missing Dependencies",
                            f"Required library not found: {e}\n\n"
                            "Please install with:\npip install PyQt6 pyvista trimesh pyvistaqt")
        return

    window = SlicerWindow()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()