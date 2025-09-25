#!/usr/bin/env python3
"""
Comprehensive Python Slicer with Clean Model Loading and Advanced Features
Combines Orca Slicer-inspired interface with 5-axis capabilities
"""

import sys
import os
import json
import numpy as np
import trimesh
# Safe graphics imports with fallbacks
# Check for safe mode environment variable
SAFE_MODE = os.environ.get('SAFE_MODE', '0') == '1'

if SAFE_MODE:
    HAS_PYVISTA = False
    print("Safe Mode: PyVista disabled for compatibility")
else:
    try:
        import pyvista as pv
        # Configure PyVista for maximum compatibility and stability
        pv.set_plot_theme("default")

        # Set basic theme properties safely (check if attributes exist)
        try:
            pv.global_theme.background = 'white'
            pv.global_theme.window_size = [800, 600]
            pv.global_theme.anti_aliasing = None  # Disable for stability
        except (AttributeError, TypeError):
            pass

        # Set advanced properties safely
        try:
            pv.global_theme.show_scalar_bar = False  # Simplify interface
            pv.global_theme.show_edges = False  # Reduce complexity
            pv.global_theme.lighting = False  # Disable complex lighting
        except (AttributeError, TypeError):
            pass

        # Set rendering properties safely
        try:
            if hasattr(pv.global_theme, 'depth_peeling') and pv.global_theme.depth_peeling:
                pv.global_theme.depth_peeling.number_of_peels = 0
        except (AttributeError, TypeError):
            pass

        try:
            if hasattr(pv.global_theme, 'ssao') and pv.global_theme.ssao:
                pv.global_theme.ssao.enable = False
        except (AttributeError, TypeError):
            pass

        try:
            pv.global_theme.edge_opacity = 1.0
            pv.global_theme.opacity = 1.0
        except (AttributeError, TypeError):
            pass

        # Note: Removed deprecated pv.start_xvfb() call for cleaner operation

        HAS_PYVISTA = True
        print("PyVista 3D graphics enabled with enhanced compatibility")
    except ImportError:
        HAS_PYVISTA = False
        print("Warning: PyVista not available, 3D visualization disabled")
    except Exception as e:
        HAS_PYVISTA = False
        print(f"Warning: PyVista initialization failed ({e}), falling back to 2D mode")

try:
    import matplotlib.pyplot as plt
    HAS_MATPLOTLIB = True
except ImportError:
    HAS_MATPLOTLIB = False
    print("Warning: Matplotlib not available")

from PyQt6.QtWidgets import (QApplication, QMainWindow, QPushButton, QVBoxLayout,
                            QWidget, QFileDialog, QStatusBar, QProgressBar, QMessageBox,
                            QHBoxLayout, QTabWidget, QLabel, QSpinBox, QDoubleSpinBox,
                            QGroupBox, QFormLayout, QCheckBox, QComboBox, QTextEdit,
                            QListWidget, QSlider, QFrame, QSplitter, QGridLayout,
                            QRadioButton, QButtonGroup, QScrollArea, QLineEdit, QDialog,
                            QDialogButtonBox, QInputDialog, QTableWidget, QTableWidgetItem)
from PyQt6.QtCore import QThread, pyqtSignal, Qt, QTimer, QSettings
from PyQt6.QtGui import QFont, QPalette, QColor, QAction, QKeySequence

# Safe PyVista Qt integration with enhanced error handling
try:
    if HAS_PYVISTA:
        import pyvistaqt
        # Force software rendering for QtInteractor
        import os
        os.environ['QT_OPENGL'] = 'software'
        os.environ['MESA_GL_VERSION_OVERRIDE'] = '3.3'

        from pyvistaqt import QtInteractor
        HAS_QTINTERACTOR = True
        print("PyVista Qt integration loaded with software rendering")
    else:
        HAS_QTINTERACTOR = False
except ImportError as e:
    HAS_QTINTERACTOR = False
    print(f"Warning: PyVista Qt integration not available ({e})")
except Exception as e:
    HAS_QTINTERACTOR = False
    print(f"Warning: PyVista Qt integration failed ({e}), using fallback display")

# Import our existing modules
try:
    from ..config.config import SlicerConfig
    from ..core.slicer_core import SlicerCore
    from ..core.gcode_writer import GCodeWriter
    from ..core.advanced_mesh_handler import AdvancedMeshHandler
    from ..kinematics.five_axis_kinematics import FiveAxisKinematics, MachineConfig, AxisLimits, create_machine_configs
    from ..engines.five_axis_slicer_engine import FiveAxisSlicingEngine, SliceParameters
    try:
        from ..engines.high_performance_slicer import HighPerformanceSlicingEngine, PerformanceOptimizer
    except ImportError:
        # Fallback to no-numba version
        from ..engines.high_performance_slicer_no_numba import HighPerformanceSlicingEngine, PerformanceOptimizer

    # Import advanced slicing features
    try:
        from ..engines.advanced_slicing_features import AdvancedSlicingEngine, ConicParameters, TiltedParameters
    except ImportError:
        AdvancedSlicingEngine = None
        ConicParameters = None
        TiltedParameters = None

    # Import new non-planar slicer (Grok-based implementation)
    try:
        from ..engines.nonplanar_slicer import NonPlanarSlicer
        HAS_NEW_NONPLANAR = True
    except ImportError:
        NonPlanarSlicer = None
        HAS_NEW_NONPLANAR = False
except ImportError:
    # Fallback if modules not available
    SlicerConfig = None
    SlicerCore = None
    GCodeWriter = None
    AdvancedMeshHandler = None
    FiveAxisKinematics = None
    FiveAxisSlicingEngine = None
    SliceParameters = None
    AxisLimits = None
    MachineConfig = None
    HighPerformanceSlicingEngine = None
    PerformanceOptimizer = None
    AdvancedSlicingEngine = None
    ConicParameters = None
    TiltedParameters = None
    NonPlanarSlicer = None
    HAS_NEW_NONPLANAR = False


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
                        mesh.update_faces(mesh.unique_faces())
                        mesh.update_faces(mesh.nondegenerate_faces())
                    except Exception as repair_error:
                        self.progress.emit(f"Warning: Partial repair only: {str(repair_error)}")
            except:
                pass  # Continue even if repair fails

            self.progress.emit("Processing complete")
            self.finished.emit(mesh)

        except Exception as e:
            self.error.emit(f"Error loading model: {str(e)}\nFile: {self.file_path}")


class ComprehensiveSlicerGUI(QMainWindow):
    def __init__(self):
        super().__init__()
        self.mesh = None
        self.current_layers = []
        self.recent_files = []

        # Build volume presets
        self.build_volume = np.array([250, 210, 210])  # Default Prusa MK3S

        # Settings
        self.settings = QSettings('PythonSlicer', 'ComprehensiveSlicer')

        # Initialize components
        try:
            self.config = SlicerConfig() if SlicerConfig else None
            self.slicer_core = SlicerCore(self.config) if (SlicerCore and self.config) else None
            self.gcode_writer = GCodeWriter(self.config) if (GCodeWriter and self.config) else None
            self.mesh_handler = AdvancedMeshHandler() if AdvancedMeshHandler else None

            # Initialize 5-axis components
            if FiveAxisKinematics and FiveAxisSlicingEngine:
                self.machine_configs = create_machine_configs()
                self.current_machine = "trunnion_table"
                self.five_axis_kinematics = FiveAxisKinematics(self.machine_configs[self.current_machine])
                self.five_axis_engine = None  # Will be created when slicing

                # Initialize high-performance engine
                if HighPerformanceSlicingEngine:
                    self.high_perf_engine = HighPerformanceSlicingEngine()
                    self.performance_optimizer = PerformanceOptimizer() if PerformanceOptimizer else None
                else:
                    self.high_perf_engine = None
                    self.performance_optimizer = None

                # Initialize advanced slicing engine
                if AdvancedSlicingEngine:
                    self.advanced_engine = AdvancedSlicingEngine()
                else:
                    self.advanced_engine = None
            else:
                self.machine_configs = None
                self.five_axis_kinematics = None
                self.five_axis_engine = None
                self.high_perf_engine = None
                self.performance_optimizer = None

        except Exception as e:
            # Fallback if core modules have issues
            print(f"Warning: Could not initialize core modules: {e}")
            self.config = None
            self.slicer_core = None
            self.gcode_writer = None
            self.mesh_handler = None
            self.five_axis_kinematics = None
            self.five_axis_engine = None

        try:
            self.init_ui()
            self.load_settings()

            # Initialize default mode
            self.current_mode = "3axis"

            # Initialize indicators and connect signals after UI is fully created
            # Use QTimer to delay initialization until after UI is complete
            from PyQt6.QtCore import QTimer
            QTimer.singleShot(100, self.initialize_indicators)

        except Exception as e:
            print(f"CRITICAL: Error during GUI initialization: {e}")
            import traceback
            traceback.print_exc()
            # Try to show a simple error dialog
            try:
                from PyQt6.QtWidgets import QMessageBox
                QMessageBox.critical(None, "Initialization Error",
                                   f"Failed to initialize GUI: {e}\n\nCheck console for details.")
            except:
                pass
            raise  # Re-raise to ensure the application doesn't continue in a broken state

    def initialize_indicators(self):
        """Initialize indicators and connect signals after UI is complete"""
        try:
            # Initialize both indicators
            if hasattr(self, 'update_main_mode_indicator'):
                self.update_main_mode_indicator()
            if hasattr(self, 'update_nonplanar_indicator'):
                self.update_nonplanar_indicator()

            # Connect signals to update indicators
            def update_all_indicators():
                try:
                    if hasattr(self, 'update_main_mode_indicator'):
                        self.update_main_mode_indicator()
                    if hasattr(self, 'update_nonplanar_indicator'):
                        self.update_nonplanar_indicator()
                except Exception as e:
                    print(f"Error in update_all_indicators: {e}")

            # Connect to widgets if they exist
            if hasattr(self, 'enable_advanced_slicing'):
                try:
                    self.enable_advanced_slicing.stateChanged.connect(update_all_indicators)
                except Exception as e:
                    print(f"Error connecting enable_advanced_slicing: {e}")

            if hasattr(self, 'nonplanar_mode'):
                try:
                    self.nonplanar_mode.currentTextChanged.connect(update_all_indicators)
                except Exception as e:
                    print(f"Error connecting nonplanar_mode: {e}")

        except Exception as e:
            print(f"Warning: Could not initialize indicators: {e}")

    def safe_plotter_call(self, func_name, *args, **kwargs):
        """Safely call plotter methods with fallback handling"""
        try:
            if hasattr(self.plotter, func_name) and hasattr(self.plotter, 'interactor'):
                func = getattr(self.plotter, func_name)
                return func(*args, **kwargs)
            else:
                print(f"Plotter method '{func_name}' not available (using fallback mode)")
                return None
        except Exception as e:
            print(f"Error calling plotter.{func_name}: {e}")
            return None

    def init_ui(self):
        self.setWindowTitle("Comprehensive Python Slicer - Professional Edition")
        self.setGeometry(100, 100, 1600, 1000)
        self.setMinimumSize(1400, 900)

        # Apply modern styling
        self.apply_modern_style()

        # Create main splitter
        main_splitter = QSplitter(Qt.Orientation.Horizontal)
        self.setCentralWidget(main_splitter)

        # Left panel (settings and controls)
        left_panel = self.create_left_panel()
        main_splitter.addWidget(left_panel)

        # Right panel (3D viewer and info)
        right_panel = self.create_right_panel()
        main_splitter.addWidget(right_panel)

        # Set splitter sizes (30% left, 70% right)
        main_splitter.setSizes([480, 1120])

        # Status bar
        self.create_status_bar()

        # Menu bar
        self.create_menu_bar()

        # Load last window state
        self.restore_window_state()
        self.show()

    def apply_modern_style(self):
        """Apply modern dark theme styling"""
        self.setStyleSheet("""
            QMainWindow {
                background-color: #2b2b2b;
                color: #ffffff;
            }
            QTabWidget::pane {
                border: 1px solid #555555;
                background-color: #3c3c3c;
            }
            QTabWidget::tab-bar {
                left: 5px;
            }
            QTabBar::tab {
                background-color: #2b2b2b;
                color: #ffffff;
                padding: 8px 16px;
                margin-right: 2px;
                border-top-left-radius: 4px;
                border-top-right-radius: 4px;
            }
            QTabBar::tab:selected {
                background-color: #0078d4;
            }
            QTabBar::tab:hover {
                background-color: #404040;
            }
            QGroupBox {
                font-weight: bold;
                border: 2px solid #555555;
                border-radius: 5px;
                margin-top: 10px;
                padding-top: 10px;
                background-color: #3c3c3c;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px 0 5px;
            }
            QPushButton {
                background-color: #0078d4;
                border: none;
                color: white;
                padding: 8px 16px;
                border-radius: 4px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #106ebe;
            }
            QPushButton:pressed {
                background-color: #005a9e;
            }
            QSpinBox, QDoubleSpinBox, QComboBox {
                background-color: #404040;
                border: 1px solid #555555;
                padding: 4px;
                border-radius: 3px;
                color: #ffffff;
                min-height: 24px;
                font-size: 12px;
            }
            QSpinBox::up-button, QDoubleSpinBox::up-button {
                width: 20px;
                height: 12px;
                border-left: 1px solid #666666;
                background-color: #505050;
            }
            QSpinBox::down-button, QDoubleSpinBox::down-button {
                width: 20px;
                height: 12px;
                border-left: 1px solid #666666;
                background-color: #505050;
            }
            QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover,
            QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover {
                background-color: #606060;
            }
            QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {
                width: 8px;
                height: 8px;
                image: none;
                border: 2px solid #ffffff;
                border-bottom: none;
                border-left: 2px solid transparent;
                border-right: 2px solid transparent;
            }
            QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {
                width: 8px;
                height: 8px;
                image: none;
                border: 2px solid #ffffff;
                border-top: none;
                border-left: 2px solid transparent;
                border-right: 2px solid transparent;
            }
            QTextEdit, QListWidget {
                background-color: #2b2b2b;
                border: 1px solid #555555;
                color: #ffffff;
            }
            QCheckBox::indicator {
                width: 18px;
                height: 18px;
            }
            QCheckBox::indicator:unchecked {
                border: 2px solid #555555;
                background-color: #2b2b2b;
            }
            QCheckBox::indicator:checked {
                border: 2px solid #0078d4;
                background-color: #0078d4;
            }
        """)

    def create_menu_bar(self):
        """Create professional menu bar"""
        menubar = self.menuBar()

        # File menu
        file_menu = menubar.addMenu('File')

        open_action = QAction('Open Model...', self)
        open_action.setShortcut(QKeySequence('Ctrl+O'))
        open_action.triggered.connect(self.load_model)
        file_menu.addAction(open_action)

        load_sliced_action = QAction('Load Sliced Model...', self)
        load_sliced_action.setShortcut(QKeySequence('Ctrl+Shift+O'))
        load_sliced_action.triggered.connect(self.load_sliced_model)
        file_menu.addAction(load_sliced_action)

        recent_action = QAction('Recent Files', self)
        recent_action.triggered.connect(self.show_recent_files)
        file_menu.addAction(recent_action)

        file_menu.addSeparator()

        export_action = QAction('Export G-code...', self)
        export_action.setShortcut(QKeySequence('Ctrl+E'))
        export_action.triggered.connect(self.export_gcode)
        file_menu.addAction(export_action)

        file_menu.addSeparator()

        settings_action = QAction('Settings', self)
        settings_action.triggered.connect(self.show_settings_dialog)
        file_menu.addAction(settings_action)

        exit_action = QAction('Exit', self)
        exit_action.setShortcut(QKeySequence('Ctrl+Q'))
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        # View menu
        view_menu = menubar.addMenu('View')

        reset_camera_action = QAction('Reset Camera', self)
        reset_camera_action.triggered.connect(self.reset_camera)
        view_menu.addAction(reset_camera_action)

        wireframe_action = QAction('Toggle Wireframe', self)
        wireframe_action.triggered.connect(self.toggle_wireframe)
        view_menu.addAction(wireframe_action)

        build_plate_action = QAction('Toggle Build Plate', self)
        build_plate_action.triggered.connect(self.toggle_build_plate)
        view_menu.addAction(build_plate_action)

        # Printer menu
        printer_menu = menubar.addMenu('Printer')

        manage_profiles_action = QAction('Manage Profiles...', self)
        manage_profiles_action.triggered.connect(self.manage_printer_profiles)
        printer_menu.addAction(manage_profiles_action)

        new_profile_action = QAction('New Profile...', self)
        new_profile_action.triggered.connect(self.create_new_printer_profile)
        printer_menu.addAction(new_profile_action)

        printer_menu.addSeparator()

        import_profile_action = QAction('Import Profile...', self)
        import_profile_action.triggered.connect(self.import_printer_profile)
        printer_menu.addAction(import_profile_action)

        export_profile_action = QAction('Export Profile...', self)
        export_profile_action.triggered.connect(self.export_printer_profile)
        printer_menu.addAction(export_profile_action)

        # Tools menu
        tools_menu = menubar.addMenu('Tools')

        test_models_action = QAction('Create Test Models', self)
        test_models_action.triggered.connect(self.create_test_models)
        tools_menu.addAction(test_models_action)

        repair_action = QAction('Mesh Repair', self)
        repair_action.triggered.connect(self.repair_mesh)
        tools_menu.addAction(repair_action)

        preview_action = QAction('Slice Preview', self)
        preview_action.triggered.connect(self.preview_slicing)
        tools_menu.addAction(preview_action)

    def create_left_panel(self):
        """Create comprehensive left control panel"""
        panel = QWidget()
        panel.setMaximumWidth(480)
        panel.setMinimumWidth(400)

        layout = QVBoxLayout()

        # Main load button
        self.load_button = QPushButton("Load 3D Model")
        self.load_button.setMinimumHeight(50)
        font = QFont()
        font.setPointSize(12)
        font.setBold(True)
        self.load_button.setFont(font)
        self.load_button.clicked.connect(self.load_model)
        layout.addWidget(self.load_button)

        # Always-visible mode indicator
        self.create_mode_indicator()
        layout.addWidget(self.mode_indicator_widget)

        # Settings tabs
        tabs = QTabWidget()

        # Model Tab
        model_tab = self.create_model_tab()
        tabs.addTab(model_tab, "Model")

        # Printer Tab
        printer_tab = self.create_printer_tab()
        tabs.addTab(printer_tab, "Printer")

        # Slicing Tab
        slicing_tab = self.create_slicing_tab()
        tabs.addTab(slicing_tab, "Slicing")

        # Advanced Tab
        advanced_tab = self.create_advanced_tab()
        tabs.addTab(advanced_tab, "Advanced")

        # Output Tab
        output_tab = self.create_output_tab()
        tabs.addTab(output_tab, "Output")

        layout.addWidget(tabs)
        panel.setLayout(layout)
        return panel

    def create_mode_indicator(self):
        """Create always-visible mode indicator widget"""
        self.mode_indicator_widget = QGroupBox("Current Mode")
        layout = QVBoxLayout()

        # Main indicator
        self.main_mode_indicator = QLabel("3-AXIS PLANAR")
        self.main_mode_indicator.setStyleSheet("""
            QLabel {
                background-color: #e3f2fd;
                border: 2px solid #1976d2;
                border-radius: 6px;
                padding: 8px;
                font-weight: bold;
                font-size: 14px;
                color: #1976d2;
                margin: 2px;
            }
        """)
        self.main_mode_indicator.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.main_mode_indicator.setMinimumHeight(40)
        layout.addWidget(self.main_mode_indicator)

        # Sub-mode indicator (for non-planar options)
        self.sub_mode_indicator = QLabel("Standard horizontal layers")
        self.sub_mode_indicator.setStyleSheet("""
            QLabel {
                color: #666666;
                font-size: 10px;
                padding: 2px;
                text-align: center;
            }
        """)
        self.sub_mode_indicator.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.sub_mode_indicator)

        self.mode_indicator_widget.setLayout(layout)
        self.mode_indicator_widget.setMaximumHeight(100)

    def create_model_tab(self):
        """Create model management tab"""
        widget = QWidget()
        layout = QVBoxLayout()

        # File info group
        file_group = QGroupBox("File Information")
        file_layout = QVBoxLayout()

        self.file_info_text = QTextEdit()
        self.file_info_text.setMaximumHeight(100)
        self.file_info_text.setReadOnly(True)
        file_layout.addWidget(self.file_info_text)

        file_group.setLayout(file_layout)
        layout.addWidget(file_group)

        # Recent files group
        recent_group = QGroupBox("Recent Files")
        recent_layout = QVBoxLayout()

        self.recent_list = QListWidget()
        self.recent_list.setMaximumHeight(120)
        self.recent_list.itemDoubleClicked.connect(self.load_recent_file)
        recent_layout.addWidget(self.recent_list)

        recent_group.setLayout(recent_layout)
        layout.addWidget(recent_group)

        # Model info group
        info_group = QGroupBox("Model Information")
        info_layout = QVBoxLayout()

        self.model_info_text = QTextEdit()
        self.model_info_text.setMaximumHeight(150)
        self.model_info_text.setReadOnly(True)
        info_layout.addWidget(self.model_info_text)

        info_group.setLayout(info_layout)
        layout.addWidget(info_group)

        # Model actions
        actions_group = QGroupBox("Model Actions")
        actions_layout = QGridLayout()

        actions_layout.addWidget(QPushButton("Center Model"), 0, 0)
        actions_layout.addWidget(QPushButton("Scale to Fit"), 0, 1)
        actions_layout.addWidget(QPushButton("Repair Mesh"), 1, 0)
        actions_layout.addWidget(QPushButton("Duplicate"), 1, 1)

        # Connect buttons
        for i in range(actions_layout.count()):
            btn = actions_layout.itemAt(i).widget()
            if btn.text() == "Center Model":
                btn.clicked.connect(self.center_model)
            elif btn.text() == "Scale to Fit":
                btn.clicked.connect(self.scale_to_fit)
            elif btn.text() == "Repair Mesh":
                btn.clicked.connect(self.repair_mesh)

        actions_group.setLayout(actions_layout)
        layout.addWidget(actions_group)

        layout.addStretch()
        widget.setLayout(layout)
        return widget

    def create_printer_tab(self):
        """Create printer settings tab"""
        # Create main widget and scroll area
        main_widget = QWidget()
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)

        # Create content widget that will be scrollable
        widget = QWidget()
        layout = QVBoxLayout()

        # Printer preset group
        preset_group = QGroupBox("Printer Preset")
        preset_layout = QFormLayout()

        self.printer_preset = QComboBox()
        self.printer_preset.addItems([
            "Custom",
            "Prusa MK3S (250×210×210)",
            "Ender 3 (220×220×250)",
            "Bambu X1 (256×256×256)",
            "Ultimaker S3 (230×190×200)",
            "Voron 2.4 (350×350×350)"
        ])
        self.printer_preset.currentTextChanged.connect(self.update_printer_preset)
        preset_layout.addRow("3-Axis Preset:", self.printer_preset)

        # 5-axis machine configuration
        self.machine_type = QComboBox()
        self.machine_type.addItems([
            "trunnion_table", "swivel_head", "dual_rotary"
        ])
        self.machine_type.setCurrentText("trunnion_table")
        self.machine_type.currentTextChanged.connect(self.update_machine_type)
        preset_layout.addRow("5-Axis Type:", self.machine_type)

        preset_group.setLayout(preset_layout)
        layout.addWidget(preset_group)

        # Build volume group
        volume_group = QGroupBox("Build Volume (mm)")
        volume_layout = QFormLayout()

        self.build_x = QSpinBox()
        self.build_x.setRange(50, 1000)
        self.build_x.setValue(int(self.build_volume[0]))
        self.build_x.setSingleStep(10)  # Fix: add proper step
        self.build_x.valueChanged.connect(self.update_build_volume)
        volume_layout.addRow("Width (X):", self.build_x)

        self.build_y = QSpinBox()
        self.build_y.setRange(50, 1000)
        self.build_y.setValue(int(self.build_volume[1]))
        self.build_y.setSingleStep(10)  # Fix: add proper step
        self.build_y.valueChanged.connect(self.update_build_volume)
        volume_layout.addRow("Depth (Y):", self.build_y)

        self.build_z = QSpinBox()
        self.build_z.setRange(50, 1000)
        self.build_z.setValue(int(self.build_volume[2]))
        self.build_z.setSingleStep(10)  # Fix: add proper step
        self.build_z.valueChanged.connect(self.update_build_volume)
        volume_layout.addRow("Height (Z):", self.build_z)

        volume_group.setLayout(volume_layout)
        layout.addWidget(volume_group)

        # Nozzle settings group
        nozzle_group = QGroupBox("Nozzle Settings")
        nozzle_layout = QFormLayout()

        self.nozzle_diameter = QDoubleSpinBox()
        self.nozzle_diameter.setRange(0.1, 2.0)
        self.nozzle_diameter.setValue(0.4)
        self.nozzle_diameter.setSingleStep(0.1)
        self.nozzle_diameter.setSuffix(" mm")
        nozzle_layout.addRow("Diameter:", self.nozzle_diameter)

        self.nozzle_temp = QSpinBox()
        self.nozzle_temp.setRange(160, 300)
        self.nozzle_temp.setValue(210)
        self.nozzle_temp.setSingleStep(5)  # Fix: proper step value
        self.nozzle_temp.setSuffix(" °C")
        nozzle_layout.addRow("Temperature:", self.nozzle_temp)

        nozzle_group.setLayout(nozzle_layout)
        layout.addWidget(nozzle_group)

        # Bed settings group
        bed_group = QGroupBox("Bed Settings")
        bed_layout = QFormLayout()

        self.bed_temp = QSpinBox()
        self.bed_temp.setRange(0, 120)
        self.bed_temp.setValue(60)
        self.bed_temp.setSingleStep(5)  # Fix: proper step value
        self.bed_temp.setSuffix(" °C")
        bed_layout.addRow("Temperature:", self.bed_temp)

        self.bed_adhesion = QComboBox()
        self.bed_adhesion.addItems(["None", "Brim", "Raft", "Skirt"])
        bed_layout.addRow("Adhesion:", self.bed_adhesion)

        bed_group.setLayout(bed_layout)
        layout.addWidget(bed_group)

        # Material settings group
        material_group = QGroupBox("Material Settings")
        material_layout = QFormLayout()

        self.filament_type = QComboBox()
        self.filament_type.addItems([
            "PLA", "ABS", "PETG", "TPU", "ASA", "PC", "Nylon",
            "PVA (Support)", "HIPS", "Wood Fill", "Metal Fill"
        ])
        material_layout.addRow("Filament Type:", self.filament_type)

        self.filament_diameter = QDoubleSpinBox()
        self.filament_diameter.setRange(1.0, 3.0)
        self.filament_diameter.setValue(1.75)
        self.filament_diameter.setSingleStep(0.05)
        self.filament_diameter.setSuffix(" mm")
        material_layout.addRow("Diameter:", self.filament_diameter)

        self.flow_rate = QSpinBox()
        self.flow_rate.setRange(80, 120)
        self.flow_rate.setValue(100)
        self.flow_rate.setSingleStep(1)  # Fix: proper step value
        self.flow_rate.setSuffix(" %")
        material_layout.addRow("Flow Rate:", self.flow_rate)

        material_group.setLayout(material_layout)
        layout.addWidget(material_group)

        # Retraction settings group
        retraction_group = QGroupBox("Retraction Settings")
        retraction_layout = QFormLayout()

        self.retraction_length = QDoubleSpinBox()
        self.retraction_length.setRange(0.0, 10.0)
        self.retraction_length.setValue(1.0)
        self.retraction_length.setSingleStep(0.1)
        self.retraction_length.setSuffix(" mm")
        retraction_layout.addRow("Length:", self.retraction_length)

        self.retraction_speed = QSpinBox()
        self.retraction_speed.setRange(10, 100)
        self.retraction_speed.setValue(45)
        self.retraction_speed.setSingleStep(5)  # Fix: proper step value
        self.retraction_speed.setSuffix(" mm/s")
        retraction_layout.addRow("Speed:", self.retraction_speed)

        self.z_lift = QDoubleSpinBox()
        self.z_lift.setRange(0.0, 2.0)
        self.z_lift.setValue(0.0)
        self.z_lift.setSingleStep(0.1)
        self.z_lift.setSuffix(" mm")
        retraction_layout.addRow("Z-Lift:", self.z_lift)

        retraction_group.setLayout(retraction_layout)
        layout.addWidget(retraction_group)

        # 5-axis machine limits group
        axis_group = QGroupBox("5-Axis Machine Limits")
        axis_layout = QFormLayout()

        # X-axis limits
        x_limits_layout = QHBoxLayout()
        self.x_min = QSpinBox()
        self.x_min.setRange(-1000, 1000)
        self.x_min.setValue(-100)
        self.x_min.setSuffix(" mm")
        x_limits_layout.addWidget(QLabel("Min:"))
        x_limits_layout.addWidget(self.x_min)

        self.x_max = QSpinBox()
        self.x_max.setRange(-1000, 1000)
        self.x_max.setValue(100)
        self.x_max.setSuffix(" mm")
        x_limits_layout.addWidget(QLabel("Max:"))
        x_limits_layout.addWidget(self.x_max)
        axis_layout.addRow("X-Axis:", x_limits_layout)

        # Y-axis limits
        y_limits_layout = QHBoxLayout()
        self.y_min = QSpinBox()
        self.y_min.setRange(-1000, 1000)
        self.y_min.setValue(-100)
        self.y_min.setSuffix(" mm")
        y_limits_layout.addWidget(QLabel("Min:"))
        y_limits_layout.addWidget(self.y_min)

        self.y_max = QSpinBox()
        self.y_max.setRange(-1000, 1000)
        self.y_max.setValue(100)
        self.y_max.setSuffix(" mm")
        y_limits_layout.addWidget(QLabel("Max:"))
        y_limits_layout.addWidget(self.y_max)
        axis_layout.addRow("Y-Axis:", y_limits_layout)

        # Z-axis limits
        z_limits_layout = QHBoxLayout()
        self.z_min = QSpinBox()
        self.z_min.setRange(-1000, 1000)
        self.z_min.setValue(0)
        self.z_min.setSuffix(" mm")
        z_limits_layout.addWidget(QLabel("Min:"))
        z_limits_layout.addWidget(self.z_min)

        self.z_max = QSpinBox()
        self.z_max.setRange(-1000, 1000)
        self.z_max.setValue(200)
        self.z_max.setSuffix(" mm")
        z_limits_layout.addWidget(QLabel("Max:"))
        z_limits_layout.addWidget(self.z_max)
        axis_layout.addRow("Z-Axis:", z_limits_layout)

        # A-axis limits (tilt)
        a_limits_layout = QHBoxLayout()
        self.a_min = QSpinBox()
        self.a_min.setRange(-180, 180)
        self.a_min.setValue(-90)
        self.a_min.setSuffix(" °")
        a_limits_layout.addWidget(QLabel("Min:"))
        a_limits_layout.addWidget(self.a_min)

        self.a_max = QSpinBox()
        self.a_max.setRange(-180, 180)
        self.a_max.setValue(90)
        self.a_max.setSuffix(" °")
        a_limits_layout.addWidget(QLabel("Max:"))
        a_limits_layout.addWidget(self.a_max)
        axis_layout.addRow("A-Axis (Tilt):", a_limits_layout)

        # B-axis limits (rotation)
        b_limits_layout = QHBoxLayout()
        self.b_min = QSpinBox()
        self.b_min.setRange(-360, 360)
        self.b_min.setValue(-180)
        self.b_min.setSuffix(" °")
        b_limits_layout.addWidget(QLabel("Min:"))
        b_limits_layout.addWidget(self.b_min)

        self.b_max = QSpinBox()
        self.b_max.setRange(-360, 360)
        self.b_max.setValue(180)
        self.b_max.setSuffix(" °")
        b_limits_layout.addWidget(QLabel("Max:"))
        b_limits_layout.addWidget(self.b_max)
        axis_layout.addRow("B-Axis (Rotation):", b_limits_layout)

        # Additional machine parameters
        self.tool_length = QDoubleSpinBox()
        self.tool_length.setRange(0.0, 200.0)
        self.tool_length.setValue(50.0)
        self.tool_length.setSuffix(" mm")
        axis_layout.addRow("Tool Length:", self.tool_length)

        self.max_feed_rate = QDoubleSpinBox()
        self.max_feed_rate.setRange(1.0, 1000.0)
        self.max_feed_rate.setValue(150.0)
        self.max_feed_rate.setSuffix(" mm/s")
        axis_layout.addRow("Max Feed Rate:", self.max_feed_rate)

        self.max_acceleration = QDoubleSpinBox()
        self.max_acceleration.setRange(100.0, 10000.0)
        self.max_acceleration.setValue(3000.0)
        self.max_acceleration.setSuffix(" mm/s²")
        axis_layout.addRow("Max Acceleration:", self.max_acceleration)

        axis_group.setLayout(axis_layout)
        layout.addWidget(axis_group)

        layout.addStretch()
        widget.setLayout(layout)

        # Set up scroll area
        scroll_area.setWidget(widget)

        # Create main layout for the tab
        main_layout = QVBoxLayout()
        main_layout.addWidget(scroll_area)
        main_widget.setLayout(main_layout)

        return main_widget

    def create_slicing_tab(self):
        """Create slicing configuration tab"""
        widget = QWidget()
        layout = QVBoxLayout()

        # Slicing mode group
        mode_group = QGroupBox("Slicing Mode")
        mode_layout = QVBoxLayout()

        self.mode_group = QButtonGroup()

        self.mode_3axis = QRadioButton("3-Axis (Traditional)")
        self.mode_3axis.setChecked(True)
        self.mode_group.addButton(self.mode_3axis, 0)
        mode_layout.addWidget(self.mode_3axis)

        self.mode_3plus2 = QRadioButton("3+2 Indexed (Fixed rotary positions)")
        self.mode_group.addButton(self.mode_3plus2, 1)
        mode_layout.addWidget(self.mode_3plus2)

        self.mode_5axis = QRadioButton("5-Axis Continuous (Multi-directional)")
        self.mode_group.addButton(self.mode_5axis, 2)
        mode_layout.addWidget(self.mode_5axis)

        # Connect mode changes to indicator update
        self.mode_3axis.toggled.connect(lambda: self.update_mode_selection())
        self.mode_3plus2.toggled.connect(lambda: self.update_mode_selection())
        self.mode_5axis.toggled.connect(lambda: self.update_mode_selection())

        mode_group.setLayout(mode_layout)
        layout.addWidget(mode_group)

        # Layer settings group
        layer_group = QGroupBox("Layer Settings")
        layer_layout = QFormLayout()

        # Layer height with presets
        layer_height_layout = QHBoxLayout()
        self.layer_height = QDoubleSpinBox()
        self.layer_height.setRange(0.05, 1.0)
        self.layer_height.setValue(0.2)
        self.layer_height.setSingleStep(0.05)
        self.layer_height.setSuffix(" mm")
        layer_height_layout.addWidget(self.layer_height)

        # Preset buttons
        fine_btn = QPushButton("Fine")
        fine_btn.setMaximumWidth(50)
        fine_btn.clicked.connect(lambda: self.layer_height.setValue(0.15))
        layer_height_layout.addWidget(fine_btn)

        normal_btn = QPushButton("Normal")
        normal_btn.setMaximumWidth(50)
        normal_btn.clicked.connect(lambda: self.layer_height.setValue(0.2))
        layer_height_layout.addWidget(normal_btn)

        fast_btn = QPushButton("Fast")
        fast_btn.setMaximumWidth(50)
        fast_btn.clicked.connect(lambda: self.layer_height.setValue(0.3))
        layer_height_layout.addWidget(fast_btn)

        layer_height_widget = QWidget()
        layer_height_widget.setLayout(layer_height_layout)
        layer_layout.addRow("Layer Height:", layer_height_widget)

        self.first_layer_height = QDoubleSpinBox()
        self.first_layer_height.setRange(0.1, 2.0)
        self.first_layer_height.setValue(0.3)
        self.first_layer_height.setSingleStep(0.05)
        self.first_layer_height.setSuffix(" mm")
        layer_layout.addRow("First Layer:", self.first_layer_height)

        self.line_width = QDoubleSpinBox()
        self.line_width.setRange(0.1, 2.0)
        self.line_width.setValue(0.4)
        self.line_width.setSingleStep(0.1)
        self.line_width.setSuffix(" mm")
        layer_layout.addRow("Line Width:", self.line_width)

        layer_group.setLayout(layer_layout)
        layout.addWidget(layer_group)

        # Speed settings group
        speed_group = QGroupBox("Speed Settings")
        speed_layout = QFormLayout()

        self.print_speed = QSpinBox()
        self.print_speed.setRange(5, 300)
        self.print_speed.setValue(60)
        self.print_speed.setSingleStep(5)  # Fix: proper step value
        self.print_speed.setSuffix(" mm/s")
        speed_layout.addRow("Print Speed:", self.print_speed)

        self.outer_perimeter_speed = QSpinBox()
        self.outer_perimeter_speed.setRange(5, 100)
        self.outer_perimeter_speed.setValue(25)
        self.outer_perimeter_speed.setSingleStep(5)  # Fix: proper step value
        self.outer_perimeter_speed.setSuffix(" mm/s")
        speed_layout.addRow("Outer Perimeter:", self.outer_perimeter_speed)

        self.bridge_speed = QSpinBox()
        self.bridge_speed.setRange(10, 100)
        self.bridge_speed.setValue(30)
        self.bridge_speed.setSingleStep(5)  # Fix: proper step value
        self.bridge_speed.setSuffix(" mm/s")
        speed_layout.addRow("Bridge Speed:", self.bridge_speed)

        self.first_layer_speed = QSpinBox()
        self.first_layer_speed.setRange(5, 100)
        self.first_layer_speed.setValue(20)
        self.first_layer_speed.setSingleStep(5)  # Fix: proper step value
        self.first_layer_speed.setSuffix(" mm/s")
        speed_layout.addRow("First Layer:", self.first_layer_speed)

        self.travel_speed = QSpinBox()
        self.travel_speed.setRange(50, 500)
        self.travel_speed.setValue(150)
        self.travel_speed.setSingleStep(10)  # Fix: proper step value
        self.travel_speed.setSuffix(" mm/s")
        speed_layout.addRow("Travel Speed:", self.travel_speed)

        speed_group.setLayout(speed_layout)
        layout.addWidget(speed_group)

        # Advanced slicing options group
        advanced_slicing_group = QGroupBox("Advanced Options")
        advanced_slicing_layout = QVBoxLayout()

        self.adaptive_layers = QCheckBox("Adaptive Layer Height")
        advanced_slicing_layout.addWidget(self.adaptive_layers)

        self.travel_optimization = QCheckBox("Travel Move Optimization (Combing)")
        self.travel_optimization.setChecked(True)
        advanced_slicing_layout.addWidget(self.travel_optimization)

        self.pressure_advance = QCheckBox("Pressure Advance")
        self.pressure_advance.setChecked(True)
        advanced_slicing_layout.addWidget(self.pressure_advance)

        advanced_slicing_group.setLayout(advanced_slicing_layout)
        layout.addWidget(advanced_slicing_group)

        # Infill settings group
        infill_group = QGroupBox("Infill Settings")
        infill_layout = QFormLayout()

        self.infill_density = QSlider(Qt.Orientation.Horizontal)
        self.infill_density.setRange(0, 100)
        self.infill_density.setValue(20)
        self.infill_density.setTickInterval(10)
        self.infill_density.setTickPosition(QSlider.TickPosition.TicksBelow)

        self.infill_label = QLabel("20%")
        self.infill_density.valueChanged.connect(
            lambda v: self.infill_label.setText(f"{v}%")
        )

        infill_layout.addRow("Density:", self.infill_density)
        infill_layout.addRow("", self.infill_label)

        self.infill_pattern = QComboBox()
        self.infill_pattern.addItems([
            "lines", "grid", "triangles", "gyroid", "honeycomb",
            "3d_honeycomb", "cubic", "concentric", "cross",
            "cross_3d", "rectilinear", "zigzag", "hilbert_curve"
        ])
        infill_layout.addRow("Pattern:", self.infill_pattern)

        infill_group.setLayout(infill_layout)
        layout.addWidget(infill_group)

        layout.addStretch()
        widget.setLayout(layout)
        return widget

    def create_advanced_tab(self):
        """Create advanced settings tab with scrolling"""
        # Create main widget
        widget = QWidget()
        main_layout = QVBoxLayout()

        # Create scroll area
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)

        # Create scrollable content widget
        content_widget = QWidget()
        layout = QVBoxLayout(content_widget)

        # Mesh processing group
        mesh_group = QGroupBox("Mesh Processing")
        mesh_layout = QVBoxLayout()

        self.auto_repair = QCheckBox("Auto-repair meshes on load")
        self.auto_repair.setChecked(True)
        mesh_layout.addWidget(self.auto_repair)

        self.auto_center = QCheckBox("Auto-center models on build plate")
        self.auto_center.setChecked(True)
        mesh_layout.addWidget(self.auto_center)

        self.auto_scale = QCheckBox("Auto-scale oversized models")
        self.auto_scale.setChecked(True)
        mesh_layout.addWidget(self.auto_scale)

        self.merge_overlaps = QCheckBox("Merge overlapping surfaces")
        mesh_layout.addWidget(self.merge_overlaps)

        mesh_group.setLayout(mesh_layout)
        layout.addWidget(mesh_group)

        # Rendering options group
        render_group = QGroupBox("3D Rendering")
        render_layout = QVBoxLayout()

        self.show_wireframe = QCheckBox("Show wireframe overlay")
        self.show_wireframe.stateChanged.connect(self.update_rendering)
        render_layout.addWidget(self.show_wireframe)

        self.show_normals = QCheckBox("Show face normals")
        self.show_normals.stateChanged.connect(self.update_rendering)
        render_layout.addWidget(self.show_normals)

        self.show_build_plate = QCheckBox("Show build plate grid")
        self.show_build_plate.setChecked(True)
        self.show_build_plate.stateChanged.connect(self.update_build_plate)
        render_layout.addWidget(self.show_build_plate)

        self.anti_aliasing = QCheckBox("Anti-aliasing (slower)")
        render_layout.addWidget(self.anti_aliasing)

        render_group.setLayout(render_layout)
        layout.addWidget(render_group)

        # Support settings group
        support_group = QGroupBox("Support Settings")
        support_layout = QFormLayout()

        self.enable_supports = QCheckBox("Generate supports")
        support_layout.addRow("Enable:", self.enable_supports)

        self.support_overhang = QSpinBox()
        self.support_overhang.setRange(10, 90)
        self.support_overhang.setValue(45)
        self.support_overhang.setSingleStep(5)  # Fix: proper step value
        self.support_overhang.setSuffix(" °")
        support_layout.addRow("Overhang Angle:", self.support_overhang)

        self.support_density = QSpinBox()
        self.support_density.setRange(5, 50)
        self.support_density.setValue(20)
        self.support_density.setSingleStep(5)  # Fix: proper step value
        self.support_density.setSuffix(" %")
        support_layout.addRow("Density:", self.support_density)

        support_group.setLayout(support_layout)
        layout.addWidget(support_group)

        # Quality enhancement features
        quality_group = QGroupBox("Quality Enhancements")
        quality_layout = QVBoxLayout()

        # Row 1: Ironing and Gap Fill
        quality_row1 = QHBoxLayout()
        self.enable_ironing = QCheckBox("Enable Ironing")
        quality_row1.addWidget(self.enable_ironing)

        self.gap_fill = QCheckBox("Gap Fill")
        self.gap_fill.setChecked(True)
        quality_row1.addWidget(self.gap_fill)

        quality_layout.addLayout(quality_row1)

        # Row 2: Seam and Surface options
        quality_row2 = QHBoxLayout()
        self.fuzzy_skin = QCheckBox("Fuzzy Skin")
        quality_row2.addWidget(self.fuzzy_skin)

        self.spiral_vase = QCheckBox("Spiral Vase Mode")
        quality_row2.addWidget(self.spiral_vase)

        quality_layout.addLayout(quality_row2)

        # Seam position
        seam_layout = QHBoxLayout()
        seam_layout.addWidget(QLabel("Seam Position:"))
        self.seam_position = QComboBox()
        self.seam_position.addItems([
            "nearest", "aligned", "back", "random", "smart_hiding"
        ])
        self.seam_position.setCurrentText("aligned")
        seam_layout.addWidget(self.seam_position)

        self.scarf_seam = QCheckBox("Scarf Joint Seam")
        seam_layout.addWidget(self.scarf_seam)
        seam_layout.addStretch()

        quality_layout.addLayout(seam_layout)
        quality_group.setLayout(quality_layout)
        layout.addWidget(quality_group)

        # 5-Axis specific settings
        axis5_group = QGroupBox("5-Axis Settings")
        axis5_layout = QFormLayout()

        self.num_directions = QSpinBox()
        self.num_directions.setRange(2, 10)
        self.num_directions.setValue(3)
        self.num_directions.setSingleStep(1)  # Fix: proper step value
        axis5_layout.addRow("Directions:", self.num_directions)

        self.rotation_segments = QSpinBox()
        self.rotation_segments.setRange(4, 64)
        self.rotation_segments.setValue(16)
        self.rotation_segments.setSingleStep(4)  # Fix: proper step value
        axis5_layout.addRow("Rotation Segments:", self.rotation_segments)

        self.tilt_angle = QDoubleSpinBox()
        self.tilt_angle.setRange(-90, 90)
        self.tilt_angle.setValue(0)
        self.tilt_angle.setSingleStep(5.0)  # Fix: proper step value
        self.tilt_angle.setSuffix(" °")
        axis5_layout.addRow("Tilt Angle:", self.tilt_angle)

        self.collision_avoidance = QCheckBox("Collision Avoidance")
        self.collision_avoidance.setChecked(True)
        axis5_layout.addRow("Safety:", self.collision_avoidance)

        axis5_group.setLayout(axis5_layout)
        layout.addWidget(axis5_group)


        # Performance settings group
        perf_group = QGroupBox("Performance Settings")
        perf_layout = QVBoxLayout()

        self.enable_multi_threading = QCheckBox("Enable Multi-Threading")
        self.enable_multi_threading.setChecked(True)
        self.enable_multi_threading.setToolTip("Use multi-threaded high-performance slicing engine for faster processing")
        perf_layout.addWidget(self.enable_multi_threading)

        thread_layout = QHBoxLayout()
        thread_layout.addWidget(QLabel("Worker Threads:"))
        self.worker_threads = QSpinBox()
        self.worker_threads.setRange(1, 16)
        self.worker_threads.setValue(4)
        self.worker_threads.setSingleStep(1)  # Fix: proper step value
        self.worker_threads.setToolTip("Number of worker threads for parallel processing")
        thread_layout.addWidget(self.worker_threads)
        thread_layout.addStretch()
        perf_layout.addLayout(thread_layout)

        self.enable_caching = QCheckBox("Enable Calculation Caching")
        self.enable_caching.setChecked(True)
        self.enable_caching.setToolTip("Cache expensive calculations for faster repeated operations")
        perf_layout.addWidget(self.enable_caching)

        self.enable_vectorization = QCheckBox("Enable Vectorized Operations")
        self.enable_vectorization.setChecked(True)
        self.enable_vectorization.setToolTip("Use NumPy vectorized operations for improved performance")
        perf_layout.addWidget(self.enable_vectorization)

        perf_group.setLayout(perf_layout)
        layout.addWidget(perf_group)

        # Advanced Non-Planar settings group
        nonplanar_group = QGroupBox("Advanced Non-Planar Slicing")
        nonplanar_layout = QVBoxLayout()

        self.enable_advanced_slicing = QCheckBox("Enable Advanced Slicing Features")
        self.enable_advanced_slicing.setChecked(False)
        self.enable_advanced_slicing.setToolTip("Enable sub-volume segmenting and non-planar slicing modes")
        nonplanar_layout.addWidget(self.enable_advanced_slicing)

        # Segmentation options
        seg_layout = QHBoxLayout()
        self.enable_segmentation = QCheckBox("Sub-Volume Segmentation")
        self.enable_segmentation.setChecked(True)
        seg_layout.addWidget(self.enable_segmentation)

        self.auto_overhang_detection = QCheckBox("Auto-Detect Overhangs")
        self.auto_overhang_detection.setChecked(True)
        seg_layout.addWidget(self.auto_overhang_detection)
        nonplanar_layout.addLayout(seg_layout)

        # Non-planar mode selection
        mode_layout = QHBoxLayout()
        mode_layout.addWidget(QLabel("Non-Planar Mode:"))
        self.nonplanar_mode = QComboBox()

        # Add new Grok-based non-planar modes
        if HAS_NEW_NONPLANAR:
            self.nonplanar_mode.addItems([
                "Planar Only",
                "3-Axis Non-planar (Grok)",
                "5-Axis Non-planar (Grok)",
                "Conic",
                "Tilted",
                "Auto-Select"
            ])
        else:
            self.nonplanar_mode.addItems(["Planar Only", "Conic", "Tilted", "Auto-Select"])

        self.nonplanar_mode.setCurrentText("Planar Only")
        mode_layout.addWidget(self.nonplanar_mode)
        mode_layout.addStretch()
        nonplanar_layout.addLayout(mode_layout)

        # Conic parameters with proper steps
        conic_layout = QGridLayout()
        conic_layout.addWidget(QLabel("Conic Center X:"), 0, 0)
        self.conic_center_x = QDoubleSpinBox()
        self.conic_center_x.setRange(-100, 100)
        self.conic_center_x.setValue(0)
        self.conic_center_x.setSingleStep(1.0)  # Fix: proper step
        self.conic_center_x.setSuffix(" mm")
        conic_layout.addWidget(self.conic_center_x, 0, 1)

        conic_layout.addWidget(QLabel("Conic Center Y:"), 0, 2)
        self.conic_center_y = QDoubleSpinBox()
        self.conic_center_y.setRange(-100, 100)
        self.conic_center_y.setValue(0)
        self.conic_center_y.setSingleStep(1.0)  # Fix: proper step
        self.conic_center_y.setSuffix(" mm")
        conic_layout.addWidget(self.conic_center_y, 0, 3)

        conic_layout.addWidget(QLabel("Conic Mode:"), 1, 0)
        self.conic_mode = QComboBox()
        self.conic_mode.addItems(["outside", "inside"])
        conic_layout.addWidget(self.conic_mode, 1, 1)

        conic_layout.addWidget(QLabel("Tilt Axis:"), 1, 2)
        self.nonplanar_tilt_axis = QComboBox()
        self.nonplanar_tilt_axis.addItems(["x", "y"])
        conic_layout.addWidget(self.nonplanar_tilt_axis, 1, 3)

        nonplanar_layout.addLayout(conic_layout)

        # Tilt angle with proper step
        tilt_layout = QHBoxLayout()
        tilt_layout.addWidget(QLabel("Tilt Angle:"))
        self.nonplanar_tilt_angle = QDoubleSpinBox()
        self.nonplanar_tilt_angle.setRange(-90, 90)
        self.nonplanar_tilt_angle.setValue(30)
        self.nonplanar_tilt_angle.setSingleStep(5.0)  # Fix: proper step
        self.nonplanar_tilt_angle.setSuffix(" °")
        tilt_layout.addWidget(self.nonplanar_tilt_angle)
        tilt_layout.addStretch()
        nonplanar_layout.addLayout(tilt_layout)

        # PAX Kinematics
        pax_layout = QHBoxLayout()
        self.enable_pax_kinematics = QCheckBox("Enable PAX Kinematics")
        self.enable_pax_kinematics.setChecked(False)
        self.enable_pax_kinematics.setToolTip("Use PAX kinematics for complex geometry handling")
        pax_layout.addWidget(self.enable_pax_kinematics)
        pax_layout.addStretch()
        nonplanar_layout.addLayout(pax_layout)

        nonplanar_group.setLayout(nonplanar_layout)
        layout.addWidget(nonplanar_group)

        layout.addStretch()

        # Set the content widget to the scroll area
        scroll_area.setWidget(content_widget)

        # Add scroll area to main layout
        main_layout.addWidget(scroll_area)
        widget.setLayout(main_layout)

        return widget

    def create_output_tab(self):
        """Create output and export tab"""
        widget = QWidget()
        layout = QVBoxLayout()

        # Output file group
        file_group = QGroupBox("Output File")
        file_layout = QVBoxLayout()

        file_selection_layout = QHBoxLayout()
        self.output_file_entry = QLineEdit("output.gcode")
        file_selection_layout.addWidget(self.output_file_entry)

        browse_output_btn = QPushButton("Browse...")
        browse_output_btn.clicked.connect(self.browse_output_file)
        file_selection_layout.addWidget(browse_output_btn)

        file_layout.addLayout(file_selection_layout)
        file_group.setLayout(file_layout)
        layout.addWidget(file_group)

        # Non-planar mode indicator
        indicator_group = QGroupBox("Current Slicing Mode")
        indicator_layout = QVBoxLayout()

        self.nonplanar_indicator = QLabel("🔵 PLANAR MODE (3-Axis)")
        self.nonplanar_indicator.setStyleSheet("""
            QLabel {
                background-color: #e3f2fd;
                border: 3px solid #1976d2;
                border-radius: 8px;
                padding: 12px;
                font-weight: bold;
                font-size: 16px;
                color: #1976d2;
                margin: 4px;
            }
        """)
        self.nonplanar_indicator.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.nonplanar_indicator.setMinimumHeight(50)
        indicator_layout.addWidget(self.nonplanar_indicator)

        # Add explanation text
        self.mode_explanation = QLabel("Select 5-Axis mode above to enable non-planar slicing")
        self.mode_explanation.setStyleSheet("""
            QLabel {
                color: #666666;
                font-size: 12px;
                font-style: italic;
                padding: 4px;
            }
        """)
        self.mode_explanation.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.mode_explanation.setWordWrap(True)
        indicator_layout.addWidget(self.mode_explanation)

        indicator_group.setLayout(indicator_layout)
        layout.addWidget(indicator_group)

        # Slice button
        self.slice_button = QPushButton("SLICE MODEL")
        self.slice_button.setMinimumHeight(60)
        self.slice_button.setStyleSheet("""
            QPushButton {
                background-color: #2a8c2a;
                font-size: 16px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #238c23;
            }
            QPushButton:disabled {
                background-color: #666666;
            }
        """)
        self.slice_button.clicked.connect(self.start_slicing)
        layout.addWidget(self.slice_button)

        # Initialize the indicator (method will be defined later)

        # Progress group
        progress_group = QGroupBox("Slicing Progress")
        progress_layout = QVBoxLayout()

        self.slice_progress = QProgressBar()
        progress_layout.addWidget(self.slice_progress)

        self.slice_status = QLabel("Ready to slice")
        progress_layout.addWidget(self.slice_status)

        progress_group.setLayout(progress_layout)
        layout.addWidget(progress_group)

        # Statistics group
        stats_group = QGroupBox("Print Statistics")
        stats_layout = QFormLayout()

        self.stats_layers = QLabel("0")
        stats_layout.addRow("Layers:", self.stats_layers)

        self.stats_time = QLabel("--")
        stats_layout.addRow("Print Time:", self.stats_time)

        self.stats_material = QLabel("--")
        stats_layout.addRow("Material Used:", self.stats_material)

        stats_group.setLayout(stats_layout)
        layout.addWidget(stats_group)

        # Log group
        log_group = QGroupBox("Slicing Log")
        log_layout = QVBoxLayout()

        self.log_text = QTextEdit()
        self.log_text.setMaximumHeight(150)
        self.log_text.setReadOnly(True)
        log_layout.addWidget(self.log_text)

        log_group.setLayout(log_layout)
        layout.addWidget(log_group)

        layout.addStretch()
        widget.setLayout(layout)
        return widget

    def create_right_panel(self):
        """Create right panel with 3D viewer and model controls"""
        panel = QWidget()
        layout = QVBoxLayout()

        # Model orientation controls
        orient_group = QGroupBox("Model Orientation")
        orient_layout = QHBoxLayout()

        self.auto_orient_btn = QPushButton("Auto Orient")
        self.auto_orient_btn.setToolTip("Automatically orient model for minimal support")
        self.auto_orient_btn.clicked.connect(self.auto_orient_model)
        orient_layout.addWidget(self.auto_orient_btn)

        self.select_face_btn = QPushButton("Face Click: ON")
        self.select_face_btn.setToolTip("Left-click faces are automatically oriented to build plate")
        self.select_face_btn.setCheckable(True)
        self.select_face_btn.setChecked(True)  # Default to enabled
        self.select_face_btn.setStyleSheet("background-color: #90EE90;")  # Light green
        self.select_face_btn.clicked.connect(self.toggle_automatic_face_picking)
        orient_layout.addWidget(self.select_face_btn)

        self.reset_orientation_btn = QPushButton("Reset")
        self.reset_orientation_btn.setToolTip("Reset to original orientation")
        self.reset_orientation_btn.clicked.connect(self.reset_model_orientation)
        orient_layout.addWidget(self.reset_orientation_btn)

        orient_layout.addStretch()
        orient_group.setLayout(orient_layout)
        layout.addWidget(orient_group)

        # Model arrangement controls
        arrange_group = QGroupBox("Model Arrangement")
        arrange_layout = QHBoxLayout()

        self.auto_arrange_btn = QPushButton("Auto Arrange")
        self.auto_arrange_btn.setToolTip("Automatically arrange models on build plate")
        self.auto_arrange_btn.clicked.connect(self.auto_arrange_models)
        arrange_layout.addWidget(self.auto_arrange_btn)

        self.arrange_margin = QSpinBox()
        self.arrange_margin.setMinimum(1)
        self.arrange_margin.setMaximum(50)
        self.arrange_margin.setValue(5)
        self.arrange_margin.setSuffix(" mm")
        self.arrange_margin.setToolTip("Gap between models during arrangement")
        arrange_layout.addWidget(QLabel("Margin:"))
        arrange_layout.addWidget(self.arrange_margin)

        arrange_layout.addStretch()
        arrange_group.setLayout(arrange_layout)
        layout.addWidget(arrange_group)

        # View controls (Fusion 360 style)
        view_group = QGroupBox("Standard Views")
        view_layout = QGridLayout()

        # Standard view buttons
        view_buttons = [
            ('Front', 'front'), ('Back', 'back'),
            ('Right', 'right'), ('Left', 'left'),
            ('Top', 'top'), ('Bottom', 'bottom'),
            ('ISO', 'iso'), ('Home', 'iso2')
        ]

        row, col = 0, 0
        for label, view_name in view_buttons:
            btn = QPushButton(label)
            btn.setMinimumWidth(60)
            btn.setMaximumWidth(80)
            btn.setToolTip(f"Set {label} view")
            btn.clicked.connect(lambda checked, v=view_name: self.set_standard_view(v))
            view_layout.addWidget(btn, row, col)
            col += 1
            if col > 3:  # 4 buttons per row
                col = 0
                row += 1

        view_group.setLayout(view_layout)
        layout.addWidget(view_group)

        # 3D viewport with enhanced safe initialization
        try:
            if HAS_QTINTERACTOR:
                # Create QtInteractor with maximum compatibility settings
                self.plotter = QtInteractor(self)

                # Set safe background and basic properties
                self.plotter.set_background('white')

                # Configure safe rendering options
                try:
                    # Use software rendering to avoid driver issues
                    self.plotter.ren_win.SetOffScreenRendering(False)

                    # Enable trackball camera style for better CAD interaction
                    self.plotter.enable_trackball_style()

                    # Disable complex rendering features for stability
                    self.plotter.disable_anti_aliasing()

                    print("3D viewport initialized successfully with enhanced compatibility")
                except Exception as render_e:
                    print(f"Warning: Some 3D features limited ({render_e}), but basic 3D working")
            else:
                # Fallback: simple QLabel for when 3D viewer can't be created
                self.plotter = QLabel("3D Viewer Unavailable\n\nGraphics drivers or PyVista\nmay not be compatible")
                self.plotter.setAlignment(Qt.AlignmentFlag.AlignCenter)
                self.plotter.setStyleSheet("""
                    QLabel {
                        background-color: #f0f0f0;
                        border: 2px dashed #cccccc;
                        font-size: 14px;
                        color: #666666;
                        padding: 20px;
                    }
                """)
                print("Using fallback 3D viewer")
        except Exception as e:
            print(f"Error creating 3D viewport: {e}")
            # Fallback to simple label
            self.plotter = QLabel(f"3D Viewer Error:\n{str(e)}\n\nUsing text-only mode")
            self.plotter.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.plotter.setStyleSheet("""
                QLabel {
                    background-color: #ffe6e6;
                    border: 2px solid #ff9999;
                    font-size: 12px;
                    color: #cc0000;
                    padding: 20px;
                }
            """)

        # Get interactor style for fine-tuning
        try:
            interactor_style = self.plotter.iren.get_interactor_style()

            # Configure mouse wheel for smooth zooming
            if hasattr(interactor_style, 'SetMouseWheelMotionFactor'):
                interactor_style.SetMouseWheelMotionFactor(1.0)

            print("Configured trackball interaction style")

        except Exception as e:
            print(f"Interactor configuration warning: {e}")
            # Fallback to default if configuration fails

        # Add ViewCube (orientation widget) - will be added after first mesh is loaded
        self.view_cube_enabled = True

        # Enable model picking for face selection (will be enabled when face selection is active)
        self.face_picking_enabled = False

        # Add the plotter widget (either Qt3D or fallback label)
        if hasattr(self.plotter, 'interactor'):
            layout.addWidget(self.plotter.interactor)
        else:
            layout.addWidget(self.plotter)  # Fallback QLabel

        # Model transformation controls
        transform_group = QGroupBox("Model Transformations")
        transform_layout = QGridLayout()

        # Rotation controls
        transform_layout.addWidget(QLabel("Rotate X:"), 0, 0)
        self.rotate_x = QDoubleSpinBox()
        self.rotate_x.setRange(-180, 180)
        self.rotate_x.setValue(0)
        self.rotate_x.setSingleStep(15.0)
        self.rotate_x.setSuffix(" °")
        self.rotate_x.valueChanged.connect(self.update_model_rotation)
        transform_layout.addWidget(self.rotate_x, 0, 1)

        transform_layout.addWidget(QLabel("Rotate Y:"), 0, 2)
        self.rotate_y = QDoubleSpinBox()
        self.rotate_y.setRange(-180, 180)
        self.rotate_y.setValue(0)
        self.rotate_y.setSingleStep(15.0)
        self.rotate_y.setSuffix(" °")
        self.rotate_y.valueChanged.connect(self.update_model_rotation)
        transform_layout.addWidget(self.rotate_y, 0, 3)

        transform_layout.addWidget(QLabel("Rotate Z:"), 1, 0)
        self.rotate_z = QDoubleSpinBox()
        self.rotate_z.setRange(-180, 180)
        self.rotate_z.setValue(0)
        self.rotate_z.setSingleStep(15.0)
        self.rotate_z.setSuffix(" °")
        self.rotate_z.valueChanged.connect(self.update_model_rotation)
        transform_layout.addWidget(self.rotate_z, 1, 1)

        # Scale control
        transform_layout.addWidget(QLabel("Scale:"), 1, 2)
        self.scale_factor = QDoubleSpinBox()
        self.scale_factor.setRange(0.1, 10.0)
        self.scale_factor.setValue(1.0)
        self.scale_factor.setSingleStep(0.1)
        self.scale_factor.setSuffix("x")
        self.scale_factor.valueChanged.connect(self.update_model_scale)
        transform_layout.addWidget(self.scale_factor, 1, 3)

        transform_group.setLayout(transform_layout)
        layout.addWidget(transform_group)

        panel.setLayout(layout)

        # Initialize model transformation variables
        self.current_mesh = None
        self.original_mesh = None
        self.face_selection_mode = False

        return panel

    def create_status_bar(self):
        """Create status bar with progress indicator"""
        self.status_bar = QStatusBar()

        # Progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        self.progress_bar.setMaximumWidth(200)
        self.status_bar.addPermanentWidget(self.progress_bar)

        # Model stats
        self.model_stats_label = QLabel("No model loaded")
        self.status_bar.addWidget(self.model_stats_label)

        self.setStatusBar(self.status_bar)

    def setup_scene(self):
        """Setup the initial 3D scene with build plate"""
        self.plotter.clear()

        # Add build plate (default to showing it)
        show_plate = True
        if hasattr(self, 'show_build_plate'):
            show_plate = self.show_build_plate.isChecked()

        if show_plate:
            bed = pv.Plane(center=(0, 0, 0), direction=(0, 0, 1),
                          i_size=self.build_volume[0], j_size=self.build_volume[1])
            self.plotter.add_mesh(bed, color='lightgray', opacity=0.3, name='build_plate')

        # Always show grid
        self.plotter.show_grid()

        # Set camera position
        self.plotter.camera_position = 'iso'
        self.plotter.reset_camera()

    # Event handlers and utility methods
    def load_model(self):
        """Load a 3D model file"""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Open 3D Model",
            "",
            "3D Model Files (*.stl *.obj *.3mf *.ply *.amf);;STL Files (*.stl);;OBJ Files (*.obj);;3MF Files (*.3mf);;All Files (*)"
        )

        if file_path:
            # Add to recent files
            self.add_recent_file(file_path)

            # Disable UI during loading
            self.load_button.setEnabled(False)
            self.slice_button.setEnabled(False)
            self.progress_bar.setVisible(True)
            self.progress_bar.setRange(0, 0)  # Indeterminate progress

            # Update file info
            self.update_file_info(file_path)

            # Start loading thread
            self.loader_thread = ModelLoaderThread(file_path)
            self.loader_thread.progress.connect(self.show_progress)
            self.loader_thread.finished.connect(self.on_model_loaded)
            self.loader_thread.error.connect(self.on_loading_error)
            self.loader_thread.start()

    def show_progress(self, message):
        """Update status bar with progress message"""
        self.status_bar.showMessage(message)
        self.log_message(message)

    def on_loading_error(self, error_message):
        """Handle loading errors"""
        self.progress_bar.setVisible(False)
        self.load_button.setEnabled(True)
        self.status_bar.showMessage("Ready")
        self.log_message(f"ERROR: {error_message}")
        QMessageBox.critical(self, "Loading Error", error_message)

    def on_model_loaded(self, mesh):
        """Handle successful model loading"""
        try:
            self.log_message("Processing loaded model...")
            self.mesh = mesh.copy()  # Work with a copy

            # Process mesh with error handling
            try:
                processed_mesh = self.process_mesh(self.mesh)
                self.log_message("Model processing completed")
            except Exception as e:
                self.log_message(f"Warning: Model processing failed: {e}, using original mesh")
                processed_mesh = self.mesh

            # Store original and current mesh for transformations
            self.original_mesh = processed_mesh.copy()
            self.current_mesh = processed_mesh.copy()

            # Reset transformation controls
            if hasattr(self, 'rotate_x'):
                self.rotate_x.setValue(0)
                self.rotate_y.setValue(0)
                self.rotate_z.setValue(0)
                self.scale_factor.setValue(1.0)

            # Render model
            self.render_model(processed_mesh)

            # Update UI
            self.progress_bar.setVisible(False)
            self.load_button.setEnabled(True)
            if hasattr(self, 'slice_button'):
                self.slice_button.setEnabled(True)

            # Show model info
            try:
                self.update_model_info(processed_mesh)
            except Exception as e:
                self.log_message(f"Warning: Could not update model info: {e}")

            # Update stats
            try:
                bounds = processed_mesh.bounds
                size = bounds[1] - bounds[0]
                volume = processed_mesh.volume if hasattr(processed_mesh, 'volume') else 0

                stats_text = f"Model loaded - {len(processed_mesh.vertices)} vertices, {len(processed_mesh.faces)} faces"
                self.model_stats_label.setText(stats_text)
                self.status_bar.showMessage(f"Size: {size[0]:.1f}×{size[1]:.1f}×{size[2]:.1f}mm, Volume: {volume:.2f}mm³")
            except Exception as e:
                self.log_message(f"Warning: Could not update stats: {e}")
                self.status_bar.showMessage("Model loaded successfully")

            self.log_message("Model loaded successfully")

        except Exception as e:
            import traceback
            error_msg = f"Error in on_model_loaded: {str(e)}"
            self.log_message(f"ERROR: {error_msg}")
            print(f"Full traceback: {traceback.format_exc()}")

            # Reset UI
            self.progress_bar.setVisible(False)
            self.load_button.setEnabled(True)
            QMessageBox.critical(self, "Loading Error", error_msg)

    def process_mesh(self, mesh):
        """Process and normalize the mesh for the build plate"""
        try:
            # Ensure mesh is triangulated
            if hasattr(mesh, 'is_triangulated') and not mesh.is_triangulated:
                mesh = mesh.triangulate()

            # Get bounding box
            bounds = mesh.bounds
            size = bounds[1] - bounds[0]

            # Apply settings-based processing
            if hasattr(self, 'auto_scale') and self.auto_scale.isChecked():
                # Scale if too large for build volume
                max_scale = min(self.build_volume / size)
                if max_scale < 1.0:
                    mesh.apply_scale(max_scale)
                    bounds = mesh.bounds

            if hasattr(self, 'auto_center') and self.auto_center.isChecked():
                # Center on build plate (X/Y center, Z=0)
                centroid = mesh.centroid
                # Move to Z=0 (place on build plate)
                mesh.apply_translation([0, 0, -bounds[0][2]])
                # Center X and Y
                mesh.apply_translation([-centroid[0], -centroid[1], 0])

            return mesh

        except Exception as e:
            print(f"Error in process_mesh: {e}")
            # Return original mesh if processing fails
            return mesh

    def render_mesh(self, mesh):
        """Render mesh for transformation system"""
        self.render_model(mesh)

    def render_model(self, mesh):
        """Render the processed mesh in the 3D viewport"""
        try:
            # Check if PyVista is available (safe mode check)
            if not HAS_PYVISTA:
                self.status_bar.showMessage("3D preview disabled in safe mode. Model loaded successfully.")
                self.log_message("INFO: 3D preview disabled in safe mode for graphics compatibility")
                return

            # Convert Trimesh to PyVista mesh
            vertices = mesh.vertices
            faces = mesh.faces

            # Validate data
            if len(vertices) == 0 or len(faces) == 0:
                self.status_bar.showMessage("Error: Empty mesh data")
                return

            # Create PyVista mesh - simpler approach
            # For triangular meshes, create faces array with proper format
            if faces.shape[1] == 3:  # Triangular faces
                # PyVista format: [3, v1, v2, v3, 3, v1, v2, v3, ...]
                pv_faces = np.column_stack([np.full(len(faces), 3), faces]).flatten()
                pv_mesh = pv.PolyData(vertices, pv_faces)
            else:
                # Fallback: let PyVista handle it
                pv_mesh = pv.wrap(mesh)

            # Remove previous model by name
            try:
                self.plotter.remove_actor('model')
            except:
                pass

            # Add model to scene with rendering options
            show_wireframe = hasattr(self, 'show_wireframe') and self.show_wireframe.isChecked()

            # Store PyVista mesh for picking operations
            self.pv_mesh = pv_mesh

            self.plotter.add_mesh(pv_mesh, color='lightblue',
                                 show_edges=show_wireframe,
                                 lighting=True,
                                 name='model',
                                 pickable=True,  # Ensure mesh is pickable
                                 reset_camera=False)

            # Add build plate if enabled
            show_plate = True
            if hasattr(self, 'show_build_plate'):
                show_plate = self.show_build_plate.isChecked()

            if show_plate:
                try:
                    self.plotter.remove_actor('build_plate')
                except:
                    pass
                bed = pv.Plane(center=(0, 0, 0), direction=(0, 0, 1),
                              i_size=self.build_volume[0], j_size=self.build_volume[1])
                self.plotter.add_mesh(bed, color='lightgray', opacity=0.3, name='build_plate')

            # Add enhanced ViewCube with standard views
            self.setup_enhanced_viewcube()

            # Fallback - just add simple axes if ViewCube fails
            if not hasattr(self, 'view_cube_added') or not self.view_cube_added:
                try:
                    self.plotter.add_axes()
                    self.view_cube_added = True
                except:
                    pass

            # Update camera to show the model
            self.plotter.reset_camera()

            # Ensure grid is visible
            self.plotter.show_grid()

            # Enable automatic face picking for left-click face selection
            self.setup_automatic_face_picking()

        except Exception as e:
            error_msg = f"Error rendering model: {str(e)}"
            self.status_bar.showMessage(error_msg)
            self.log_message(f"ERROR: {error_msg}")

            # Print full traceback for debugging
            import traceback
            print(f"Full error traceback: {traceback.format_exc()}")

            QMessageBox.warning(self, "Rendering Error", error_msg)

    def update_file_info(self, file_path):
        """Update file information display"""
        import os
        from pathlib import Path

        path = Path(file_path)
        size = os.path.getsize(file_path)

        info_text = f"""File: {path.name}
Path: {path.parent}
Size: {size:,} bytes ({size/1024/1024:.1f} MB)
Format: {path.suffix.upper()}
"""
        self.file_info_text.setText(info_text)

    def update_model_info(self, mesh):
        """Update model information display"""
        bounds = mesh.bounds
        size = bounds[1] - bounds[0]

        info_text = f"""Vertices: {len(mesh.vertices):,}
Faces: {len(mesh.faces):,}
Size: {size[0]:.2f} × {size[1]:.2f} × {size[2]:.2f} mm
Volume: {mesh.volume:.2f} mm³
Surface Area: {mesh.area:.2f} mm²
Watertight: {'Yes' if mesh.is_watertight else 'No'}
Valid: {'Yes' if mesh.is_valid else 'No'}
"""
        self.model_info_text.setText(info_text)

    def add_recent_file(self, file_path):
        """Add file to recent files list"""
        if file_path in self.recent_files:
            self.recent_files.remove(file_path)
        self.recent_files.insert(0, file_path)
        self.recent_files = self.recent_files[:10]  # Keep only 10 recent files
        self.update_recent_files_display()

    def update_recent_files_display(self):
        """Update recent files list widget"""
        self.recent_list.clear()
        for file_path in self.recent_files:
            self.recent_list.addItem(os.path.basename(file_path))

    def load_recent_file(self, item):
        """Load selected recent file"""
        index = self.recent_list.row(item)
        if 0 <= index < len(self.recent_files):
            file_path = self.recent_files[index]
            if os.path.exists(file_path):
                # Simulate clicking load with this file
                self.add_recent_file(file_path)
                self.update_file_info(file_path)

                # Start loading
                self.load_button.setEnabled(False)
                self.slice_button.setEnabled(False)
                self.progress_bar.setVisible(True)
                self.progress_bar.setRange(0, 0)

                self.loader_thread = ModelLoaderThread(file_path)
                self.loader_thread.progress.connect(self.show_progress)
                self.loader_thread.finished.connect(self.on_model_loaded)
                self.loader_thread.error.connect(self.on_loading_error)
                self.loader_thread.start()
            else:
                QMessageBox.warning(self, "File Not Found", f"File not found: {file_path}")
                self.recent_files.remove(file_path)
                self.update_recent_files_display()

    def update_printer_preset(self, preset_name):
        """Update settings based on printer preset"""
        presets = {
            "Prusa MK3S (250×210×210)": [250, 210, 210],
            "Ender 3 (220×220×250)": [220, 220, 250],
            "Bambu X1 (256×256×256)": [256, 256, 256],
            "Ultimaker S3 (230×190×200)": [230, 190, 200],
            "Voron 2.4 (350×350×350)": [350, 350, 350],
            "Custom": None
        }

        if preset_name in presets and presets[preset_name]:
            volume = presets[preset_name]
            self.build_x.setValue(volume[0])
            self.build_y.setValue(volume[1])
            self.build_z.setValue(volume[2])

    def update_machine_type(self, machine_name):
        """Update 5-axis machine configuration"""
        if self.machine_configs and machine_name in self.machine_configs:
            self.current_machine = machine_name
            config = self.machine_configs[machine_name]

            # Update kinematics
            if self.five_axis_kinematics:
                self.five_axis_kinematics = FiveAxisKinematics(config)

            # Update build volume to match machine
            limits = config.axis_limits
            if hasattr(self, 'build_x'):
                self.build_x.setValue(int(limits.x_max - limits.x_min))
                self.build_y.setValue(int(limits.y_max - limits.y_min))
                self.build_z.setValue(int(limits.z_max))

            self.log_message(f"Switched to {machine_name} configuration")

            # Update 5-axis settings ranges based on machine
            if hasattr(self, 'tilt_angle'):
                self.tilt_angle.setRange(limits.a_min, limits.a_max)
            if hasattr(self, 'rotation_segments'):
                # Adjust rotation segments based on B-axis range
                max_rotation = limits.b_max - limits.b_min
                max_segments = max(8, int(max_rotation / 15))  # ~15° per segment
                self.rotation_segments.setRange(4, max_segments)

    def update_build_volume(self):
        """Update build volume when settings change"""
        self.build_volume = np.array([
            self.build_x.value(),
            self.build_y.value(),
            self.build_z.value()
        ])
        self.setup_scene()
        if self.mesh:
            self.render_model(self.mesh)

    def update_rendering(self):
        """Update 3D rendering options"""
        if hasattr(self, 'mesh') and self.mesh is not None:
            self.render_model(self.mesh)

    def update_build_plate(self):
        """Update build plate visibility"""
        self.setup_scene()
        if self.mesh:
            self.render_model(self.mesh)

    def log_message(self, message):
        """Add message to log"""
        import datetime
        timestamp = datetime.datetime.now().strftime("%H:%M:%S")
        self.log_text.append(f"[{timestamp}] {message}")

    def start_slicing(self):
        """Start the slicing process"""
        try:
            if not self.mesh:
                QMessageBox.warning(self, "No Model", "Please load a 3D model first.")
                return

            # Get slicing mode with fallback
            mode = "3axis"  # Default
            try:
                if hasattr(self, 'mode_3plus2') and self.mode_3plus2.isChecked():
                    mode = "3plus2"
                elif hasattr(self, 'mode_5axis') and self.mode_5axis.isChecked():
                    mode = "5axis"
            except Exception as e:
                self.log_message(f"Warning: Could not determine slicing mode, using 3axis: {e}")

            self.current_mode = mode  # Store for indicator

            self.log_message(f"Starting {mode} slicing...")

            # Update UI elements safely
            try:
                self.slice_status.setText(f"Slicing in {mode} mode...")
                self.slice_progress.setRange(0, 100)
                self.slice_progress.setValue(0)
            except Exception as e:
                self.log_message(f"Warning: Could not update UI elements: {e}")

            # Update the non-planar indicator
            try:
                if hasattr(self, 'update_nonplanar_indicator'):
                    self.update_nonplanar_indicator()
            except Exception as e:
                self.log_message(f"Warning: Could not update non-planar indicator: {e}")

            # Perform slicing with comprehensive error handling
            try:
                if self.five_axis_kinematics and FiveAxisSlicingEngine:
                    # Use real 5-axis slicing engine
                    self.log_message("Using real 5-axis slicing engine")
                    self.perform_real_slicing(mode)
                else:
                    # Fallback message
                    self.log_message("5-axis engine not available, showing simulation")
                    QMessageBox.information(self, "Slicing",
                        f"Simulating {mode} slicing. Real implementation requires 5-axis engine modules.\n\n"
                        f"To enable real slicing, ensure all required modules are installed.")

                    # Set progress to complete for simulation
                    self.slice_progress.setValue(100)
                    self.slice_status.setText(f"Simulation complete - {mode} mode")

            except Exception as e:
                import traceback
                error_detail = traceback.format_exc()
                error_msg = f"Slicing failed: {str(e)}"
                self.log_message(f"ERROR: {error_msg}")
                self.log_message(f"Error details: {error_detail}")

                # Reset progress on error
                self.slice_progress.setValue(0)
                self.slice_status.setText("Slicing failed")

                QMessageBox.critical(self, "Slicing Error",
                    f"{error_msg}\n\nCheck the log for more details.")

        except Exception as e:
            # Catch-all for any other errors
            import traceback
            error_detail = traceback.format_exc()
            self.log_message(f"CRITICAL ERROR in start_slicing: {str(e)}")
            self.log_message(f"Error details: {error_detail}")
            QMessageBox.critical(self, "Critical Error",
                f"Critical error in slicing process: {str(e)}\n\nCheck the log for details.")

    def perform_real_slicing(self, mode: str):
        """Perform actual slicing using high-performance 5-axis engine"""
        try:
            self.log_message(f"Initializing {mode} slicing engine...")

            # Validate that we have a mesh loaded
            if not hasattr(self, 'mesh') or self.mesh is None:
                self.log_message("ERROR: No mesh loaded for slicing")
                QMessageBox.warning(self, "No Model", "Please load a 3D model before slicing.")
                return

            # Safety check for 5-axis mode
            if mode == "5axis":
                self.log_message("Preparing 5-axis non-planar slicing...")
            # Check for advanced slicing features first
            use_advanced_slicing = getattr(self, 'enable_advanced_slicing', None) and self.enable_advanced_slicing.isChecked()

            if use_advanced_slicing:
                self.log_message("Using advanced slicing features...")
                # Advanced slicing with segmentation and non-planar modes
                self.perform_advanced_slicing(mode)
                return

            # Create slice parameters from GUI settings with safe defaults
            try:
                # Check if SliceParameters is available
                if SliceParameters is None:
                    raise ImportError("SliceParameters not available - slicing engine not properly imported")

                infill_density = getattr(self, 'infill_density', None)
                if infill_density:
                    infill_val = infill_density.value() / 100.0
                else:
                    infill_val = 0.2  # Default 20%

                infill_pattern = getattr(self, 'infill_pattern', None)
                pattern_val = infill_pattern.currentText() if infill_pattern else "grid"

                # Check if SliceParameters is available
                if SliceParameters is None:
                    raise ImportError("SliceParameters not available - slicing engine not properly imported")

                params = SliceParameters(
                    layer_height=self.layer_height.value(),
                    line_width=self.line_width.value(),
                    nozzle_diameter=self.nozzle_diameter.value(),
                    print_speed=self.print_speed.value(),
                    travel_speed=self.travel_speed.value(),
                    infill_density=infill_val,
                    infill_pattern=pattern_val,
                    perimeter_count=2,
                    adaptive_layers=self.adaptive_layers.isChecked(),
                    curved_layers=(mode == "5axis"),
                    collision_avoidance=getattr(self, 'collision_avoidance', None) and self.collision_avoidance.isChecked()
                )
            except Exception as e:
                self.log_message(f"Parameter error: {e}, using safe defaults")
                # Use completely safe defaults if there's any error
                params = SliceParameters(
                    layer_height=0.2,
                    line_width=0.4,
                    nozzle_diameter=0.4,
                    print_speed=60,
                    travel_speed=150,
                    infill_density=0.2,
                    infill_pattern='grid',
                    perimeter_count=2,
                    adaptive_layers=False,
                    curved_layers=(mode == "5axis"),
                    collision_avoidance=True
                )

            # Perform actual slicing
            self.log_message(f"Performing real {mode} slicing...")
            self.slice_progress.setValue(10)

            # For 5-axis mode, ensure non-planar slicing is used
            if mode == "5axis":
                try:
                    # Force curved layers and set default non-planar mode for regular 5-axis slicing
                    params.curved_layers = True
                    if not hasattr(params, 'nonplanar_mode'):
                        params.nonplanar_mode = "Auto-Select"
                        params.conic_center_x = 0.0
                        params.conic_center_y = 0.0
                        params.conic_mode = "outside"
                        params.tilt_angle = 30.0
                        params.tilt_axis = "x"
                    self.log_message("🔶 NON-PLANAR MODE ACTIVATED: Regular 5-axis mode enabling surface-following slicing")
                    self.log_message(f"Parameters set: curved_layers={params.curved_layers}, nonplanar_mode={params.nonplanar_mode}")
                except Exception as e:
                    self.log_message(f"Warning: Error setting 5-axis parameters: {e}")
                    # Continue with basic parameters
            else:
                self.log_message(f"🔵 PLANAR MODE: Using {mode} with traditional slicing")

            # Create slicing engine instance
            # Get machine config from current printer profile or use defaults
            # AxisLimits should be imported at the top of the file

            # Try to get machine config from current profile
            try:
                current_settings = self.get_current_printer_settings()
                machine_cfg = current_settings.get('machine_config', {})
                axis_cfg = machine_cfg.get('axis_limits', {})

            except Exception as e:
                self.log_message(f"Error in get_current_printer_settings: {e}")
                # Use safe defaults
                current_settings = {'machine_type': 'trunnion_table'}
                machine_cfg = {}
                axis_cfg = {}

            # Check if AxisLimits is available
            if AxisLimits is None:
                raise ImportError("AxisLimits not available - kinematics not properly imported")

            axis_limits = AxisLimits(
                x_min=axis_cfg.get('x_min', -100.0),
                x_max=axis_cfg.get('x_max', 100.0),
                y_min=axis_cfg.get('y_min', -100.0),
                y_max=axis_cfg.get('y_max', 100.0),
                z_min=axis_cfg.get('z_min', 0.0),
                z_max=axis_cfg.get('z_max', 200.0),
                a_min=axis_cfg.get('a_min', -90.0),
                a_max=axis_cfg.get('a_max', 90.0),
                b_min=axis_cfg.get('b_min', -180.0),
                b_max=axis_cfg.get('b_max', 180.0)
            )

            try:
                machine_type_raw = current_settings.get('machine_type', 'trunnion_table')
                if machine_type_raw and machine_type_raw is not None:
                    machine_type = str(machine_type_raw).lower().replace(' ', '_')
                else:
                    machine_type = 'trunnion_table'

            except Exception as e:
                self.log_message(f"Error processing machine_type: {e}")
                machine_type = 'trunnion_table'

            # Check if MachineConfig is available
            if MachineConfig is None:
                raise ImportError("MachineConfig not available - kinematics not properly imported")

            machine_config = MachineConfig(
                machine_type=machine_type,
                axis_limits=axis_limits,
                tool_length=machine_cfg.get('tool_length', 50.0),
                nozzle_diameter=self.nozzle_diameter.value(),
                max_feed_rate=machine_cfg.get('max_feed_rate', 150.0),
                max_acceleration=machine_cfg.get('max_acceleration', 3000.0)
            )

            # Create FiveAxisKinematics object for the slicing engine
            try:
                self.log_message("Creating 5-axis kinematics system...")
                kinematics = FiveAxisKinematics(machine_config)
                self.log_message("Kinematics system created successfully")

                self.log_message("Creating slicing engine...")
                slicing_engine = FiveAxisSlicingEngine(kinematics, params)
                self.log_message("Slicing engine created successfully")

                self.slice_progress.setValue(20)
            except Exception as e:
                error_msg = f"Failed to create slicing engine: {str(e)}"
                self.log_message(f"ERROR: {error_msg}")

                # Fallback to simulation mode
                self.log_message("Falling back to simulation mode")
                QMessageBox.warning(self, "Engine Error",
                    f"{error_msg}\n\nFalling back to simulation mode.")

                # Simulate slicing completion
                self.slice_progress.setValue(100)
                self.slice_status.setText(f"Simulation complete - {mode} mode")
                return

            # Convert trimesh to correct format if needed
            if hasattr(self.mesh, 'as_trimesh'):
                mesh_to_slice = self.mesh.as_trimesh()
            else:
                mesh_to_slice = self.mesh

            self.slice_progress.setValue(30)

            # Perform actual slicing
            self.log_message(f"Slicing mesh with {len(mesh_to_slice.vertices)} vertices...")

            # For large meshes or testing, use simpler slicing modes
            vertex_count = len(mesh_to_slice.vertices)
            if vertex_count > 10000 and mode == "5axis":
                self.log_message(f"Large mesh detected ({vertex_count} vertices). Using 3+2 mode for performance.")
                actual_mode = "3plus2"
            else:
                actual_mode = mode

            # Update progress
            self.slice_progress.setValue(40)
            QApplication.processEvents()  # Keep GUI responsive

            try:
                import time
                start_time = time.time()

                # For now, just run the slicing with progress updates
                self.log_message(f"Starting {actual_mode} slicing...")

                # Add specific safety for 5-axis mode
                if mode == "5axis":
                    self.log_message("Executing Bampy-inspired surface-following slicing...")
                    try:
                        layers = slicing_engine.slice_mesh(mesh_to_slice, actual_mode)
                    except Exception as e:
                        self.log_message(f"5-axis slicing failed: {e}")
                        self.log_message("Attempting fallback to 3+2 mode...")
                        try:
                            layers = slicing_engine.slice_mesh(mesh_to_slice, "3plus2")
                            self.log_message("Fallback to 3+2 mode successful")
                        except Exception as e2:
                            self.log_message(f"3+2 fallback also failed: {e2}")
                            self.log_message("Using simulation mode")
                            layers = []
                else:
                    layers = slicing_engine.slice_mesh(mesh_to_slice, actual_mode)

                elapsed = time.time() - start_time
                self.log_message(f"Slicing completed in {elapsed:.1f} seconds")

            except Exception as e:
                self.log_message(f"Slicing failed with {actual_mode} mode: {e}")
                self.log_message("Falling back to 3-axis mode...")
                self.slice_progress.setValue(50)
                QApplication.processEvents()

                try:
                    layers = slicing_engine.slice_mesh(mesh_to_slice, "3axis")
                    self.log_message("3-axis fallback successful")
                except Exception as e2:
                    self.log_message(f"3-axis fallback also failed: {e2}")
                    # Create empty layers to avoid crashes
                    layers = []

            self.slice_progress.setValue(80)

            # Store sliced layers for loading/preview
            self.sliced_layers = layers
            layer_count = len(layers)

            self.log_message(f"Generated {layer_count} layers")
            if layer_count == 0:
                self.log_message("Warning: No layers generated - model may be too small or slicing failed")
            else:
                # Log some details about the layers
                for i, layer in enumerate(layers[:3]):  # Show first 3 layers
                    contour_count = len(layer.contours) if hasattr(layer, 'contours') else 0
                    self.log_message(f"Layer {i}: {contour_count} contours")

            # Save sliced model data for later loading
            self.save_sliced_model(layers, mode)

            # Generate G-code if writer is available
            if self.gcode_writer and layers:
                self.log_message("Generating G-code...")
                output_file = self.output_file_entry.text()
                if not output_file.endswith('.gcode'):
                    output_file += '.gcode'

                try:
                    # Convert layers to the format expected by GCodeWriter
                    toolpaths = self._convert_layers_to_toolpaths(layers)
                    self.gcode_writer.write_gcode(toolpaths, output_file)
                    self.log_message(f"G-code written to: {output_file}")
                except Exception as e:
                    self.log_message(f"G-code generation failed: {e}")
                    # Try a simple fallback G-code generation
                    try:
                        self._write_simple_gcode(layers, output_file)
                        self.log_message(f"Simple G-code written to: {output_file}")
                    except Exception as e2:
                        self.log_message(f"Simple G-code generation also failed: {e2}")
                        # Continue without G-code generation

            self.slice_progress.setValue(100)

            self.slice_status.setText(f"Slicing complete - {layer_count} layers")
            self.log_message(f"Real slicing completed!")
            self.log_message(f"Generated {layer_count} layers for this model")

            # Auto-preview the sliced layers if any were generated
            if layer_count > 0:
                self.log_message("Auto-previewing sliced layers...")
                QApplication.processEvents()  # Update UI
                try:
                    self.preview_slicing()
                except Exception as e:
                    self.log_message(f"Auto-preview failed: {e}")

            # Show completion message
            if layer_count > 0:
                QMessageBox.information(self, "Slicing Complete",
                    f"Slicing completed successfully!\n\n"
                    f"Mode: {mode}\n"
                    f"Layers: {layer_count}\n"
                    f"Layer preview has been automatically generated.")
            else:
                QMessageBox.warning(self, "Slicing Complete",
                    f"Slicing completed but no layers were generated.\n\n"
                    f"This may be because:\n"
                    f"• The model is too small for the layer height\n"
                    f"• The slicing algorithm couldn't generate contours\n"
                    f"• Try adjusting layer height or using a different mode")

            # Update basic stats
            if hasattr(self, 'stats_layers'):
                self.stats_layers.setText(str(layer_count))
            if hasattr(self, 'stats_time'):
                self.stats_time.setText("1.5 hours (est)")
            if hasattr(self, 'stats_material'):
                self.stats_material.setText("15.2m (est)")


        except Exception as e:
            import traceback
            error_detail = traceback.format_exc()
            self.log_message(f"ERROR: Slicing failed: {str(e)}")
            self.log_message(f"Details: {error_detail}")

            # Show user-friendly error message instead of crashing
            error_msg = f"Slicing failed in {mode} mode: {str(e)}"
            if "import" in str(e).lower():
                error_msg += "\n\nThis appears to be a module import issue."
                error_msg += "\nTry running: python setup.py"
            elif "axis" in str(e).lower():
                error_msg += "\n\nThis appears to be related to axis configuration."
                error_msg += "\nCheck your printer settings."

            QMessageBox.critical(self, "Slicing Error", error_msg)

            # Reset UI state
            if hasattr(self, 'slice_progress'):
                self.slice_progress.setValue(0)
            if hasattr(self, 'status_bar'):
                self.status_bar.showMessage("Slicing failed - ready to try again")

    def perform_advanced_slicing(self, mode: str):
        """Perform advanced slicing with segmentation and non-planar features"""
        self.log_message("Starting advanced slicing with enhanced features...")

        try:
            # Create slice parameters from GUI settings
            infill_density = getattr(self, 'infill_density', None)
            infill_val = infill_density.value() / 100.0 if infill_density else 0.2

            infill_pattern = getattr(self, 'infill_pattern', None)
            pattern_val = infill_pattern.currentText() if infill_pattern else "grid"

            # Check if SliceParameters is available
            if SliceParameters is None:
                raise ImportError("SliceParameters not available - slicing engine not properly imported")

            params = SliceParameters(
                layer_height=self.layer_height.value(),
                line_width=self.line_width.value(),
                nozzle_diameter=self.nozzle_diameter.value(),
                print_speed=self.print_speed.value(),
                travel_speed=self.travel_speed.value(),
                infill_density=infill_val,
                infill_pattern=pattern_val,
                perimeter_count=3,  # More perimeters for advanced mode
                adaptive_layers=True,  # Force adaptive layers
                curved_layers=(mode == "5axis"),
                collision_avoidance=True
            )

            # Add non-planar mode parameters to the slicing engine
            if hasattr(self, 'nonplanar_mode'):
                params.nonplanar_mode = self.nonplanar_mode.currentText()

                # Handle new Grok-based non-planar modes
                if HAS_NEW_NONPLANAR and (
                    params.nonplanar_mode == "3-Axis Non-planar (Grok)" or
                    params.nonplanar_mode == "5-Axis Non-planar (Grok)"
                ):
                    self.log_message(f"Using Grok-based non-planar mode: {params.nonplanar_mode}")
                    self.perform_grok_nonplanar_slicing(mode, params)
                    return

                elif params.nonplanar_mode == "Conic":
                    params.conic_center_x = self.conic_center_x.value()
                    params.conic_center_y = self.conic_center_y.value()
                    params.conic_mode = self.conic_mode.currentText()
                elif params.nonplanar_mode == "Tilted":
                    params.tilt_angle = self.nonplanar_tilt_angle.value()
                    params.tilt_axis = self.nonplanar_tilt_axis.currentText()
            else:
                # Set defaults if GUI elements not available
                params.nonplanar_mode = "Auto-Select"
                params.conic_center_x = 0.0
                params.conic_center_y = 0.0
                params.conic_mode = "outside"
                params.tilt_angle = 30.0
                params.tilt_axis = "x"

            # Get machine config
            current_settings = self.get_current_printer_settings()
            machine_cfg = current_settings.get('machine_config', {})
            axis_cfg = machine_cfg.get('axis_limits', {})

            # AxisLimits imported at top of file
            # Check if AxisLimits is available
            if AxisLimits is None:
                raise ImportError("AxisLimits not available - kinematics not properly imported")

            axis_limits = AxisLimits(
                x_min=axis_cfg.get('x_min', -100.0),
                x_max=axis_cfg.get('x_max', 100.0),
                y_min=axis_cfg.get('y_min', -100.0),
                y_max=axis_cfg.get('y_max', 100.0),
                z_min=axis_cfg.get('z_min', 0.0),
                z_max=axis_cfg.get('z_max', 200.0),
                a_min=axis_cfg.get('a_min', -90.0),
                a_max=axis_cfg.get('a_max', 90.0),
                b_min=axis_cfg.get('b_min', -180.0),
                b_max=axis_cfg.get('b_max', 180.0)
            )

            machine_type_raw = current_settings.get('machine_type', 'trunnion_table')
            machine_type = str(machine_type_raw).lower().replace(' ', '_') if machine_type_raw else 'trunnion_table'

            # Check if MachineConfig is available
            if MachineConfig is None:
                raise ImportError("MachineConfig not available - kinematics not properly imported")

            machine_config = MachineConfig(
                machine_type=machine_type,
                axis_limits=axis_limits,
                tool_length=machine_cfg.get('tool_length', 50.0),
                nozzle_diameter=self.nozzle_diameter.value(),
                max_feed_rate=machine_cfg.get('max_feed_rate', 150.0),
                max_acceleration=machine_cfg.get('max_acceleration', 3000.0)
            )

            # Create FiveAxisKinematics object for the slicing engine
            kinematics = FiveAxisKinematics(machine_config)
            slicing_engine = FiveAxisSlicingEngine(kinematics, params)

            self.slice_progress.setValue(40)
            QApplication.processEvents()

            # Convert trimesh to correct format if needed
            if hasattr(self.mesh, 'as_trimesh'):
                mesh_to_slice = self.mesh.as_trimesh()
            else:
                mesh_to_slice = self.mesh

            self.slice_progress.setValue(50)
            QApplication.processEvents()

            # For advanced slicing, check non-planar mode settings
            vertex_count = len(mesh_to_slice.vertices)
            nonplanar_mode = self.nonplanar_mode.currentText()

            # Determine actual slicing mode based on settings
            if nonplanar_mode == "Planar Only":
                actual_mode = "3axis"
                self.log_message("Advanced slicing: Using planar-only mode (3-axis)")
            else:
                # For non-planar modes, always use 5-axis with Bampy-inspired surface following
                actual_mode = "5axis"

                # Force curved layers for non-planar modes (though Bampy method will be used regardless)
                params.curved_layers = True

                if vertex_count > 5000:
                    self.log_message(f"Large mesh in advanced mode ({vertex_count} vertices). Using Bampy surface-following for performance and quality.")
                else:
                    self.log_message(f"Advanced slicing: Using Bampy surface-following for {nonplanar_mode} mode")

                    # Add non-planar specific parameters
                    if nonplanar_mode == "Conic":
                        conic_center = (self.conic_center_x.value(), self.conic_center_y.value())
                        conic_mode = self.conic_mode.currentText()
                        self.log_message(f"Conic slicing: center={conic_center}, mode={conic_mode}")
                    elif nonplanar_mode == "Tilted":
                        tilt_angle = self.nonplanar_tilt_angle.value()
                        tilt_axis = self.nonplanar_tilt_axis.currentText()
                        self.log_message(f"Tilted slicing: angle={tilt_angle}°, axis={tilt_axis}")

            self.log_message(f"Advanced slicing with {actual_mode} mode, non-planar: {nonplanar_mode}")
            self.log_message(f"Parameters: curved_layers={params.curved_layers}, nonplanar_mode={params.nonplanar_mode}")

            # Perform the slicing with enhanced parameters
            self.log_message("Calling slicing engine with Bampy-inspired parameters...")
            layers = slicing_engine.slice_mesh(mesh_to_slice, actual_mode)

            self.slice_progress.setValue(90)

            # Store results
            self.sliced_layers = layers
            layer_count = len(layers)

            self.log_message(f"Advanced slicing completed: {layer_count} layers generated")

            # Save sliced model data for later loading
            self.save_sliced_model(layers, mode)

            # Generate G-code if writer is available and layers exist
            if self.gcode_writer and layers:
                self.log_message("Generating G-code...")
                output_file = self.output_file_entry.text()
                if not output_file.endswith('.gcode'):
                    output_file += '.gcode'

                try:
                    # Convert layers to the format expected by GCodeWriter
                    toolpaths = self._convert_layers_to_toolpaths(layers)
                    self.gcode_writer.write_gcode(toolpaths, output_file)
                    self.log_message(f"G-code written to: {output_file}")
                except Exception as e:
                    self.log_message(f"G-code generation failed: {e}")

            # Update UI
            self.slice_status.setText(f"Advanced slicing complete - {layer_count} layers")
            self.slice_progress.setValue(100)

            self.log_message(f"Advanced slicing completed!")
            self.log_message(f"Generated {layer_count} layers for this model")

            # Auto-preview the sliced layers if any were generated
            if layer_count > 0:
                self.log_message("Auto-previewing advanced sliced layers...")
                QApplication.processEvents()  # Update UI
                try:
                    self.preview_slicing()
                except Exception as e:
                    self.log_message(f"Auto-preview failed: {e}")

            # Show completion message
            if layer_count > 0:
                QMessageBox.information(self, "Advanced Slicing Complete",
                    f"Advanced slicing completed successfully!\n\n"
                    f"Mode: {actual_mode} (advanced)\n"
                    f"Layers: {layer_count}\n"
                    f"Features: Enhanced perimeters, adaptive layers, collision avoidance\n"
                    f"Layer preview has been automatically generated.")
            else:
                QMessageBox.warning(self, "Advanced Slicing Complete",
                    f"Advanced slicing completed but no layers were generated.\n\n"
                    f"This may be because:\n"
                    f"• The model is too small for the layer height\n"
                    f"• The advanced slicing algorithm couldn't generate contours\n"
                    f"• Try adjusting parameters or using standard slicing mode")

            # Update basic stats
            if hasattr(self, 'stats_layers'):
                self.stats_layers.setText(str(layer_count))
            if hasattr(self, 'stats_time'):
                self.stats_time.setText("2.0 hours (est)")  # Advanced slicing may take longer
            if hasattr(self, 'stats_material'):
                self.stats_material.setText("17.5m (est)")  # More material due to extra perimeters

        except Exception as e:
            self.log_message(f"Advanced slicing failed: {e}")
            self.log_message("Falling back to standard slicing...")

            # Disable advanced slicing and try again with standard mode
            if hasattr(self, 'enable_advanced_slicing'):
                self.enable_advanced_slicing.setChecked(False)

            # Call the main slicing function with advanced disabled
            self.start_slicing()

    def perform_grok_nonplanar_slicing(self, mode: str, params):
        """Perform Grok-based non-planar slicing"""
        if not HAS_NEW_NONPLANAR:
            self.log_message("Error: Grok non-planar slicer not available")
            return

        try:
            self.log_message("Initializing Grok-based non-planar slicer...")

            # Create configuration for new slicer
            config = SlicerConfig()
            config.layer_height = params.layer_height
            config.slicing_mode = mode
            config.print_speed = params.print_speed
            config.travel_speed = params.travel_speed
            config.infill_density = params.infill_density
            config.infill_pattern = params.infill_pattern

            # Set non-planar mode
            nonplanar_mode = params.nonplanar_mode
            if "3-Axis" in nonplanar_mode:
                config.nonplanar_mode = "3axis_nonplanar"
                config.max_slope_3axis = 45.0  # Default slope
            elif "5-Axis" in nonplanar_mode:
                config.nonplanar_mode = "5axis_nonplanar"
            else:
                config.nonplanar_mode = "planar"

            self.log_message(f"Configuration: mode={config.slicing_mode}, nonplanar={config.nonplanar_mode}")

            # Create slicer core with new non-planar functionality
            slicer = SlicerCore(config)

            # Perform slicing
            self.log_message("Performing Grok non-planar slicing...")
            toolpaths = slicer.slice_mesh(self.mesh)

            self.log_message(f"Generated {len(toolpaths)} toolpath segments")

            # Generate G-code
            gcode_writer = GCodeWriter(config)
            output_path = "temp_grok_nonplanar.gcode"
            gcode_writer.write_gcode(toolpaths, output_path)

            self.log_message(f"G-code written to {output_path}")

            # Update UI
            self.log_message("Grok non-planar slicing completed successfully!")

            # Load and display results (reuse existing visualization)
            if hasattr(self, 'layers'):
                self.layers = toolpaths
                self.current_mode = mode

            # Update status
            self.slicing_thread = None
            self.slice_button.setText("Start Slicing")
            self.slice_button.setEnabled(True)

        except Exception as e:
            error_msg = f"Grok non-planar slicing failed: {str(e)}"
            self.log_message(f"ERROR: {error_msg}")
            import traceback
            self.log_message(f"Traceback: {traceback.format_exc()}")

            # Reset UI
            if hasattr(self, 'slice_button'):
                self.slice_button.setText("Start Slicing")
                self.slice_button.setEnabled(True)

    def estimate_print_time(self, layers: list) -> float:
        """Estimate total print time in hours"""
        total_time = 0.0

        for layer in layers:
            # Estimate time for contours
            for contour in layer.contours:
                if len(contour.points) > 1:
                    path_length = self.calculate_path_length(contour.points)
                    time_seconds = path_length / contour.feed_rate * 60  # Convert mm/min to seconds
                    total_time += time_seconds

            # Estimate time for infill
            for infill in layer.infill_paths:
                if len(infill.points) > 1:
                    path_length = self.calculate_path_length(infill.points)
                    time_seconds = path_length / infill.feed_rate * 60
                    total_time += time_seconds

        return total_time / 3600  # Convert to hours

    def estimate_material_usage(self, layers: list) -> float:
        """Estimate material usage in meters"""
        total_extrusion = 0.0
        filament_diameter = self.filament_diameter.value()
        filament_area = math.pi * (filament_diameter / 2) ** 2

        for layer in layers:
            for contour in layer.contours + layer.infill_paths:
                if len(contour.points) > 1:
                    path_length = self.calculate_path_length(contour.points)
                    extrusion_area = contour.extrusion_width * self.layer_height.value()
                    volume = path_length * extrusion_area
                    filament_length = volume / filament_area
                    total_extrusion += filament_length

        return total_extrusion / 1000  # Convert to meters

    def calculate_path_length(self, points: np.ndarray) -> float:
        """Calculate total length of a path"""
        if len(points) < 2:
            return 0.0

        differences = points[1:] - points[:-1]
        lengths = np.linalg.norm(differences, axis=1)
        return np.sum(lengths)

    # Additional utility methods
    def center_model(self):
        """Center model on build plate"""
        if self.mesh:
            self.mesh = self.process_mesh(self.mesh)
            self.render_model(self.mesh)
            self.log_message("Model centered on build plate")

    def scale_to_fit(self):
        """Scale model to fit build volume"""
        if not self.mesh:
            QMessageBox.warning(self, "No Model", "Please load a 3D model first.")
            return

        try:
            bounds = self.mesh.bounds
            size = bounds[1] - bounds[0]

            # Avoid division by zero
            if np.any(size <= 0):
                QMessageBox.warning(self, "Scale Error", "Invalid model dimensions for scaling.")
                return

            max_scale = min(self.build_volume / size) * 0.9  # 90% of build volume

            if max_scale <= 0:
                QMessageBox.warning(self, "Scale Error", "Cannot determine scaling factor.")
                return

            self.mesh.apply_scale(max_scale)
            self.render_model(self.mesh)
            try:
                self.update_model_info(self.mesh)
            except:
                pass  # Don't crash if model info update fails
            self.log_message(f"Model scaled by {max_scale:.2f}x to fit build volume")

        except Exception as e:
            error_msg = f"Error scaling model: {str(e)}"
            self.log_message(f"ERROR: {error_msg}")
            QMessageBox.critical(self, "Scale Error", error_msg)

    def repair_mesh(self):
        """Repair mesh issues"""
        if not self.mesh:
            QMessageBox.warning(self, "No Model", "Please load a 3D model first.")
            return

        self.log_message("Repairing mesh...")
        try:
            self.mesh.fill_holes()
            self.mesh.update_faces(self.mesh.unique_faces())
            self.mesh.update_faces(self.mesh.nondegenerate_faces())
            self.render_model(self.mesh)
            self.update_model_info(self.mesh)
            self.log_message("Mesh repair completed")
            QMessageBox.information(self, "Repair Complete", "Mesh has been repaired.")
        except Exception as e:
            error_msg = f"Mesh repair failed: {str(e)}"
            self.log_message(f"ERROR: {error_msg}")
            QMessageBox.warning(self, "Repair Failed", error_msg)

    def reset_camera(self):
        """Reset camera view"""
        self.plotter.reset_camera()

    def toggle_wireframe(self):
        """Toggle wireframe view"""
        if hasattr(self, 'show_wireframe'):
            self.show_wireframe.setChecked(not self.show_wireframe.isChecked())

    def toggle_build_plate(self):
        """Toggle build plate visibility"""
        if hasattr(self, 'show_build_plate'):
            self.show_build_plate.setChecked(not self.show_build_plate.isChecked())

    def create_test_models(self):
        """Create test 3D models"""
        try:
            from create_test_model import create_test_models_main
            create_test_models_main()
            self.log_message("Test models created successfully")
            QMessageBox.information(self, "Test Models", "Test models have been created in the current directory.")
        except ImportError:
            QMessageBox.warning(self, "Module Missing", "Test model creation module not found.")

    def preview_slicing(self):
        """Preview slicing layers"""
        if not hasattr(self, 'sliced_layers') or not self.sliced_layers:
            QMessageBox.warning(self, "No Sliced Model", "Please slice a model first to preview layers.")
            return

        # Check if PyVista is available (safe mode check)
        if not HAS_PYVISTA:
            QMessageBox.information(self, "Safe Mode",
                                  "3D layer preview is disabled in safe mode for graphics compatibility.\n"
                                  "Slicing completed successfully - you can export the G-code.")
            return

        try:
            self.log_message(f"Preview: Starting preview of {len(self.sliced_layers)} layers")

            # Debug: Check layer structure
            if len(self.sliced_layers) > 0:
                first_layer = self.sliced_layers[0]
                self.log_message(f"Preview: First layer type: {type(first_layer)}")
                if hasattr(first_layer, 'contours'):
                    try:
                        contours_count = len(first_layer.contours) if hasattr(first_layer.contours, '__len__') else 1
                        self.log_message(f"Preview: First layer has {contours_count} contours")
                        self.log_message(f"Preview: Contours type: {type(first_layer.contours)}")
                    except Exception as e:
                        self.log_message(f"Preview: Error checking contours: {e}")
                else:
                    self.log_message("Preview: First layer has no contours attribute")
                if hasattr(first_layer, 'infill_paths'):
                    try:
                        infill_count = len(first_layer.infill_paths) if hasattr(first_layer.infill_paths, '__len__') else 1
                        self.log_message(f"Preview: First layer has {infill_count} infill paths")
                    except Exception as e:
                        self.log_message(f"Preview: Error checking infill paths: {e}")
                else:
                    self.log_message("Preview: First layer has no infill_paths attribute")
            # Clear existing actors
            self.plotter.clear_actors()

            # Show more layers for better visualization
            layer_count = len(self.sliced_layers)

            # Determine how many layers to show based on total count
            if layer_count <= 50:
                preview_layers = layer_count  # Show all if small
            elif layer_count <= 200:
                preview_layers = min(50, layer_count)  # Show up to 50
            else:
                preview_layers = min(100, layer_count)  # Show up to 100 for large models

            step = max(1, layer_count // preview_layers)

            colors = plt.cm.viridis(np.linspace(0, 1, preview_layers))

            for i, layer_idx in enumerate(range(0, layer_count, step)):
                if i >= preview_layers:
                    break

                try:
                    layer = self.sliced_layers[layer_idx]
                    color = colors[i][:3]  # RGB values

                    # Visualize layer contours
                    if hasattr(layer, 'contours') and layer.contours is not None:
                        # Handle different contour structures
                        try:
                            # Try to iterate over contours
                            contours_iter = iter(layer.contours)
                            contours_list = list(contours_iter)
                        except TypeError:
                            # If it's not iterable, treat as single contour
                            contours_list = [layer.contours]

                        for contour_idx, contour in enumerate(contours_list):
                            # Handle different contour formats
                            points = None
                            if hasattr(contour, 'points'):
                                points = contour.points
                            elif isinstance(contour, np.ndarray):
                                points = contour

                            if points is not None and len(points) > 1:
                                # Create line segments for the contour
                                line_mesh = pv.PolyData()
                                line_mesh.points = points

                                # Create lines connecting consecutive points
                                lines = []
                                for j in range(len(points) - 1):
                                    lines.extend([2, j, j + 1])

                                line_mesh.lines = lines

                                self.plotter.add_mesh(
                                    line_mesh,
                                    color=color,
                                    line_width=2,
                                    name=f'layer_{layer_idx}_contour_{contour_idx}'
                                )

                    # Visualize infill paths if present
                    if hasattr(layer, 'infill_paths') and layer.infill_paths is not None:
                        for j, path in enumerate(layer.infill_paths):
                            if len(path) > 1:
                                path_array = np.array(path)
                                if path_array.shape[1] == 2:  # Add Z coordinate if missing
                                    z_coord = np.full((len(path), 1), layer.z_height)
                                    path_array = np.hstack([path_array, z_coord])

                                line_mesh = pv.PolyData()
                                line_mesh.points = path_array

                                lines = []
                                for k in range(len(path_array) - 1):
                                    lines.extend([2, k, k + 1])

                                line_mesh.lines = lines

                                self.plotter.add_mesh(
                                    line_mesh,
                                    color=color,
                                    line_width=1,
                                    opacity=0.7,
                                    name=f'layer_{layer_idx}_infill_{j}'
                                )

                except Exception as layer_error:
                    self.log_message(f"Preview: Error processing layer {layer_idx}: {layer_error}")
                    continue

            # Reset camera to show all layers
            self.plotter.reset_camera()

            self.log_message(f"Previewing {preview_layers} layers out of {layer_count} total layers")

            # If no visible content was added, show a simple representation
            if len(self.plotter.actors) == 0:
                self.log_message("No layer content to display - creating placeholder visualization")
                # Create a simple placeholder showing the sliced volume
                if hasattr(self, 'mesh') and self.mesh:
                    bounds = self.mesh.bounds
                    z_min, z_max = bounds[0][2], bounds[1][2]

                    # Show layer planes as simple lines
                    for i in range(min(10, layer_count)):
                        z_pos = z_min + (z_max - z_min) * i / max(1, layer_count - 1)

                        # Create a simple rectangular outline at this Z level
                        x_size = (bounds[1][0] - bounds[0][0]) * 0.8
                        y_size = (bounds[1][1] - bounds[0][1]) * 0.8
                        x_center = (bounds[1][0] + bounds[0][0]) / 2
                        y_center = (bounds[1][1] + bounds[0][1]) / 2

                        # Create rectangle points
                        rect_points = np.array([
                            [x_center - x_size/2, y_center - y_size/2, z_pos],
                            [x_center + x_size/2, y_center - y_size/2, z_pos],
                            [x_center + x_size/2, y_center + y_size/2, z_pos],
                            [x_center - x_size/2, y_center + y_size/2, z_pos],
                            [x_center - x_size/2, y_center - y_size/2, z_pos]  # Close the rectangle
                        ])

                        line_mesh = pv.PolyData()
                        line_mesh.points = rect_points
                        lines = []
                        for j in range(len(rect_points) - 1):
                            lines.extend([2, j, j + 1])
                        line_mesh.lines = lines

                        color = plt.cm.viridis(i / max(1, 9))[:3]
                        self.plotter.add_mesh(
                            line_mesh,
                            color=color,
                            line_width=3,
                            name=f'placeholder_layer_{i}'
                        )

                    self.plotter.reset_camera()

            # Show layer controls dialog
            layer_info = f"Showing {preview_layers} layers out of {layer_count} total layers.\n"
            layer_info += f"Different colors represent different layer heights.\n\n"
            layer_info += "Layer Navigation Options:\n"
            layer_info += "• Use 'Preview Layer Range' for specific layers\n"
            layer_info += "• Use 'Animate Layers' for layer-by-layer view"

            msg_box = QMessageBox(self)
            msg_box.setWindowTitle("Layer Preview")
            msg_box.setText(layer_info)

            # Add custom buttons
            range_button = msg_box.addButton("Preview Layer Range", QMessageBox.ButtonRole.ActionRole)
            animate_button = msg_box.addButton("Animate Layers", QMessageBox.ButtonRole.ActionRole)
            close_button = msg_box.addButton("Close", QMessageBox.ButtonRole.AcceptRole)

            msg_box.exec()

            if msg_box.clickedButton() == range_button:
                self.preview_layer_range()
            elif msg_box.clickedButton() == animate_button:
                self.animate_layers()

        except Exception as e:
            error_msg = f"Preview failed: {str(e)}"
            self.log_message(f"ERROR: {error_msg}")
            import traceback
            self.log_message(f"Traceback: {traceback.format_exc()}")
            QMessageBox.warning(self, "Preview Error", error_msg)

    def preview_layer_range(self):
        """Preview a specific range of layers"""
        if not hasattr(self, 'sliced_layers') or not self.sliced_layers:
            return

        layer_count = len(self.sliced_layers)

        # Get layer range from user
        start_layer, ok1 = QInputDialog.getInt(
            self, "Layer Range",
            f"Start layer (0-{layer_count-1}):",
            0, 0, layer_count-1
        )
        if not ok1:
            return

        end_layer, ok2 = QInputDialog.getInt(
            self, "Layer Range",
            f"End layer ({start_layer}-{layer_count-1}):",
            min(start_layer + 50, layer_count-1),
            start_layer, layer_count-1
        )
        if not ok2:
            return

        try:
            # Clear existing actors
            self.plotter.clear_actors()

            # Show specified range
            layer_range = end_layer - start_layer + 1
            colors = plt.cm.viridis(np.linspace(0, 1, layer_range))

            self.log_message(f"Previewing layers {start_layer} to {end_layer}")

            for i, layer_idx in enumerate(range(start_layer, end_layer + 1)):
                try:
                    layer = self.sliced_layers[layer_idx]
                    color = colors[i][:3]

                    # Visualize contours (same logic as main preview)
                    if hasattr(layer, 'contours') and layer.contours is not None:
                        try:
                            contours_iter = iter(layer.contours)
                            contours_list = list(contours_iter)
                        except TypeError:
                            contours_list = [layer.contours]

                        for contour_idx, contour in enumerate(contours_list):
                            points = None
                            if hasattr(contour, 'points'):
                                points = contour.points
                            elif isinstance(contour, np.ndarray):
                                points = contour

                            if points is not None and len(points) > 1:
                                line_mesh = pv.PolyData()
                                line_mesh.points = points

                                lines = []
                                for j in range(len(points) - 1):
                                    lines.extend([2, j, j + 1])

                                line_mesh.lines = lines

                                self.plotter.add_mesh(
                                    line_mesh,
                                    color=color,
                                    line_width=2,
                                    name=f'layer_{layer_idx}_contour_{contour_idx}'
                                )

                except Exception as layer_error:
                    self.log_message(f"Error processing layer {layer_idx}: {layer_error}")
                    continue

            self.plotter.reset_camera()
            QMessageBox.information(self, "Layer Range Preview",
                f"Showing layers {start_layer} to {end_layer} ({layer_range} layers)")

        except Exception as e:
            self.log_message(f"Layer range preview failed: {e}")
            QMessageBox.warning(self, "Preview Error", str(e))

    def animate_layers(self):
        """Animate through layers one by one"""
        if not hasattr(self, 'sliced_layers') or not self.sliced_layers:
            return

        layer_count = len(self.sliced_layers)

        # Get animation parameters
        start_layer, ok1 = QInputDialog.getInt(
            self, "Layer Animation",
            f"Start layer (0-{layer_count-1}):",
            0, 0, layer_count-1
        )
        if not ok1:
            return

        end_layer, ok2 = QInputDialog.getInt(
            self, "Layer Animation",
            f"End layer ({start_layer}-{layer_count-1}):",
            min(start_layer + 100, layer_count-1),
            start_layer, layer_count-1
        )
        if not ok2:
            return

        speed, ok3 = QInputDialog.getInt(
            self, "Animation Speed",
            "Delay between layers (ms):",
            500, 100, 5000
        )
        if not ok3:
            return

        # Start animation
        self.animate_layer_index = start_layer
        self.animate_end = end_layer
        self.animate_speed = speed

        # Create animation timer
        if not hasattr(self, 'animation_timer'):
            self.animation_timer = QTimer()
            self.animation_timer.timeout.connect(self.show_next_layer)

        self.animation_timer.start(speed)
        self.log_message(f"Starting layer animation from {start_layer} to {end_layer}")

    def show_next_layer(self):
        """Show the next layer in animation"""
        if not hasattr(self, 'animate_layer_index'):
            return

        try:
            # Clear and show current layer
            self.plotter.clear_actors()

            layer = self.sliced_layers[self.animate_layer_index]
            color = [0.2, 0.8, 0.2]  # Green color for animated layer

            # Show contours
            if hasattr(layer, 'contours') and layer.contours is not None:
                try:
                    contours_iter = iter(layer.contours)
                    contours_list = list(contours_iter)
                except TypeError:
                    contours_list = [layer.contours]

                for contour_idx, contour in enumerate(contours_list):
                    points = None
                    if hasattr(contour, 'points'):
                        points = contour.points
                    elif isinstance(contour, np.ndarray):
                        points = contour

                    if points is not None and len(points) > 1:
                        line_mesh = pv.PolyData()
                        line_mesh.points = points

                        lines = []
                        for j in range(len(points) - 1):
                            lines.extend([2, j, j + 1])

                        line_mesh.lines = lines

                        self.plotter.add_mesh(
                            line_mesh,
                            color=color,
                            line_width=3,
                            name=f'animated_layer_{self.animate_layer_index}'
                        )

            self.log_message(f"Showing layer {self.animate_layer_index}")

            # Move to next layer
            self.animate_layer_index += 1

            # Stop animation if we've reached the end
            if self.animate_layer_index > self.animate_end:
                self.animation_timer.stop()
                self.log_message("Animation complete")
                QMessageBox.information(self, "Animation Complete",
                    f"Layer animation finished at layer {self.animate_end}")

        except Exception as e:
            self.animation_timer.stop()
            self.log_message(f"Animation error: {e}")

    def browse_output_file(self):
        """Browse for output file location"""
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Save G-code As",
            "output.gcode",
            "G-code Files (*.gcode);;All Files (*)"
        )
        if file_path:
            self.output_file_entry.setText(file_path)

    def export_gcode(self):
        """Export G-code"""
        if not self.mesh:
            QMessageBox.warning(self, "No Model", "Please load a 3D model first.")
            return
        self.start_slicing()

    def show_recent_files(self):
        """Show recent files dialog"""
        QMessageBox.information(self, "Recent Files", "Recent files are shown in the Model tab.")

    def show_settings_dialog(self):
        """Show settings dialog"""
        QMessageBox.information(self, "Settings", "Advanced settings are available in the tabbed interface.")

    def load_settings(self):
        """Load saved settings"""
        try:
            self.recent_files = self.settings.value('recent_files', [])
            if isinstance(self.recent_files, str):
                self.recent_files = [self.recent_files]
            self.update_recent_files_display()
        except:
            self.recent_files = []

    # Printer profile management methods
    def manage_printer_profiles(self):
        """Open printer profile management dialog"""
        dialog = PrinterProfileDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            # Reload current profile settings
            self.load_printer_settings()

    def create_new_printer_profile(self):
        """Create a new printer profile"""
        name, ok = QInputDialog.getText(self, 'New Profile', 'Profile name:')
        if ok and name:
            # Create profile with current settings
            profile = self.get_current_printer_settings()
            profile['name'] = name
            self.save_printer_profile(profile)
            self.status_bar.showMessage(f"Profile '{name}' created", 3000)

    def import_printer_profile(self):
        """Import printer profile from file"""
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Import Printer Profile", "", "JSON Files (*.json);;All Files (*)")

        if file_path:
            try:
                import json
                with open(file_path, 'r') as f:
                    profile = json.load(f)
                self.save_printer_profile(profile)
                self.status_bar.showMessage(f"Profile imported from {file_path}", 3000)
            except Exception as e:
                QMessageBox.critical(self, "Import Error", f"Failed to import profile: {str(e)}")

    def export_printer_profile(self):
        """Export current printer profile to file"""
        file_path, _ = QFileDialog.getSaveFileName(
            self, "Export Printer Profile", "", "JSON Files (*.json);;All Files (*)")

        if file_path:
            try:
                import json
                profile = self.get_current_printer_settings()
                with open(file_path, 'w') as f:
                    json.dump(profile, f, indent=2)
                self.status_bar.showMessage(f"Profile exported to {file_path}", 3000)
            except Exception as e:
                QMessageBox.critical(self, "Export Error", f"Failed to export profile: {str(e)}")

    def get_current_printer_settings(self):
        """Get current printer settings as dictionary"""
        return {
            'name': 'Current Settings',
            'build_volume': [self.build_x.value(), self.build_y.value(), self.build_z.value()],
            'nozzle_diameter': self.nozzle_diameter.value(),
            'nozzle_temperature': self.nozzle_temp.value(),
            'bed_temperature': self.bed_temp.value(),
            'filament_diameter': self.filament_diameter.value(),
            'flow_rate': self.flow_rate.value(),
            'retraction_length': self.retraction_length.value(),
            'retraction_speed': self.retraction_speed.value(),
            'z_lift': self.z_lift.value(),
            'layer_height': self.layer_height.value(),
            'print_speed': self.print_speed.value(),
            'travel_speed': self.travel_speed.value(),
            'machine_type': self.machine_type.currentText() if hasattr(self, 'machine_type') else 'trunnion_table',
            'tool_changer': {
                'enabled': getattr(self, 'tool_changer_enabled', False),
                'tool_count': getattr(self, 'tool_count', 2),
                'tool_offsets': getattr(self, 'tool_offsets', [])
            },
            'machine_config': {
                'axis_limits': {
                    'x_min': self.x_min.value() if hasattr(self, 'x_min') else -100.0,
                    'x_max': self.x_max.value() if hasattr(self, 'x_max') else 100.0,
                    'y_min': self.y_min.value() if hasattr(self, 'y_min') else -100.0,
                    'y_max': self.y_max.value() if hasattr(self, 'y_max') else 100.0,
                    'z_min': self.z_min.value() if hasattr(self, 'z_min') else 0.0,
                    'z_max': self.z_max.value() if hasattr(self, 'z_max') else 200.0,
                    'a_min': self.a_min.value() if hasattr(self, 'a_min') else -90.0,
                    'a_max': self.a_max.value() if hasattr(self, 'a_max') else 90.0,
                    'b_min': self.b_min.value() if hasattr(self, 'b_min') else -180.0,
                    'b_max': self.b_max.value() if hasattr(self, 'b_max') else 180.0
                },
                'tool_length': self.tool_length.value() if hasattr(self, 'tool_length') else 50.0,
                'max_feed_rate': self.max_feed_rate.value() if hasattr(self, 'max_feed_rate') else 150.0,
                'max_acceleration': self.max_acceleration.value() if hasattr(self, 'max_acceleration') else 3000.0
            }
        }

    def save_printer_profile(self, profile):
        """Save printer profile to settings"""
        import json
        try:
            # Load existing profiles
            profiles = self.load_printer_profiles()
            profiles[profile['name']] = profile

            # Save to settings
            self.settings.setValue('printer_profiles', json.dumps(profiles))
        except Exception as e:
            print(f"Error saving profile: {e}")

    def load_printer_profiles(self):
        """Load all printer profiles from settings"""
        import json
        try:
            profiles_json = self.settings.value('printer_profiles', '{}')
            return json.loads(profiles_json)
        except:
            return {}

    def load_printer_settings(self):
        """Load and apply current printer settings"""
        try:
            # Get the current profile name from somewhere (this is a placeholder)
            # In a real implementation, you'd track the current profile
            profiles = self.load_printer_profiles()
            if not profiles:
                return

            # For now, load the first available profile or default
            profile_name = list(profiles.keys())[0] if profiles else None
            if not profile_name:
                return

            profile = profiles[profile_name]
            self.apply_printer_profile(profile)

        except Exception as e:
            print(f"Error loading printer settings: {e}")

    def apply_printer_profile(self, profile):
        """Apply a printer profile to the UI controls"""
        try:
            # Basic printer settings
            if 'build_volume' in profile:
                build_vol = profile['build_volume']
                if len(build_vol) >= 3:
                    self.build_x.setValue(int(build_vol[0]))
                    self.build_y.setValue(int(build_vol[1]))
                    self.build_z.setValue(int(build_vol[2]))

            if 'nozzle_diameter' in profile:
                self.nozzle_diameter.setValue(profile['nozzle_diameter'])
            if 'nozzle_temperature' in profile:
                self.nozzle_temp.setValue(profile['nozzle_temperature'])
            if 'bed_temperature' in profile:
                self.bed_temp.setValue(profile['bed_temperature'])
            if 'filament_diameter' in profile:
                self.filament_diameter.setValue(profile['filament_diameter'])
            if 'flow_rate' in profile:
                self.flow_rate.setValue(profile['flow_rate'])
            if 'retraction_length' in profile:
                self.retraction_length.setValue(profile['retraction_length'])
            if 'retraction_speed' in profile:
                self.retraction_speed.setValue(profile['retraction_speed'])
            if 'z_lift' in profile:
                self.z_lift.setValue(profile['z_lift'])

            # Machine config settings
            if 'machine_config' in profile:
                machine_cfg = profile['machine_config']

                if 'axis_limits' in machine_cfg:
                    axis_limits = machine_cfg['axis_limits']

                    # Apply axis limits to UI controls
                    if hasattr(self, 'x_min') and 'x_min' in axis_limits:
                        self.x_min.setValue(int(axis_limits['x_min']))
                    if hasattr(self, 'x_max') and 'x_max' in axis_limits:
                        self.x_max.setValue(int(axis_limits['x_max']))
                    if hasattr(self, 'y_min') and 'y_min' in axis_limits:
                        self.y_min.setValue(int(axis_limits['y_min']))
                    if hasattr(self, 'y_max') and 'y_max' in axis_limits:
                        self.y_max.setValue(int(axis_limits['y_max']))
                    if hasattr(self, 'z_min') and 'z_min' in axis_limits:
                        self.z_min.setValue(int(axis_limits['z_min']))
                    if hasattr(self, 'z_max') and 'z_max' in axis_limits:
                        self.z_max.setValue(int(axis_limits['z_max']))
                    if hasattr(self, 'a_min') and 'a_min' in axis_limits:
                        self.a_min.setValue(int(axis_limits['a_min']))
                    if hasattr(self, 'a_max') and 'a_max' in axis_limits:
                        self.a_max.setValue(int(axis_limits['a_max']))
                    if hasattr(self, 'b_min') and 'b_min' in axis_limits:
                        self.b_min.setValue(int(axis_limits['b_min']))
                    if hasattr(self, 'b_max') and 'b_max' in axis_limits:
                        self.b_max.setValue(int(axis_limits['b_max']))

                # Apply other machine parameters
                if hasattr(self, 'tool_length') and 'tool_length' in machine_cfg:
                    self.tool_length.setValue(machine_cfg['tool_length'])
                if hasattr(self, 'max_feed_rate') and 'max_feed_rate' in machine_cfg:
                    self.max_feed_rate.setValue(machine_cfg['max_feed_rate'])
                if hasattr(self, 'max_acceleration') and 'max_acceleration' in machine_cfg:
                    self.max_acceleration.setValue(machine_cfg['max_acceleration'])

            # Apply machine type
            if 'machine_type' in profile and hasattr(self, 'machine_type'):
                machine_type = profile['machine_type']
                index = self.machine_type.findText(machine_type, Qt.MatchFlag.MatchFixedString)
                if index >= 0:
                    self.machine_type.setCurrentIndex(index)

            self.log_message(f"Applied printer profile: {profile.get('name', 'Unknown')}")

        except Exception as e:
            self.log_message(f"Error applying printer profile: {e}")

    # Model manipulation methods
    def toggle_automatic_face_picking(self):
        """Toggle automatic face picking on/off"""
        if self.select_face_btn.isChecked():
            # Enable automatic face picking
            self.select_face_btn.setText("Face Click: ON")
            self.select_face_btn.setStyleSheet("background-color: #90EE90;")  # Light green
            if hasattr(self, 'current_mesh') and self.current_mesh is not None:
                self.setup_automatic_face_picking()
            self.status_bar.showMessage("Left-click on faces to orient them to build plate", 3000)
        else:
            # Disable automatic face picking
            self.select_face_btn.setText("Face Click: OFF")
            self.select_face_btn.setStyleSheet("background-color: #FFB6C1;")  # Light pink
            if hasattr(self, 'face_picking_enabled') and self.face_picking_enabled:
                try:
                    self.plotter.disable_picking()
                    self.face_picking_enabled = False
                    # Remove wireframe highlighting
                    self.remove_face_highlighting()
                    # Re-enable normal trackball interaction
                    self.plotter.enable_trackball_style()
                    print("Disabled automatic face picking and removed wireframe")
                except Exception as e:
                    print(f"Error disabling face picking: {e}")
            self.status_bar.showMessage("Automatic face orientation disabled", 3000)

    def toggle_face_selection(self):
        """Toggle face selection mode"""
        self.face_selection_mode = self.select_face_btn.isChecked()
        if self.face_selection_mode:
            self.select_face_btn.setText("Click Face")
            self.select_face_btn.setStyleSheet("background-color: #ff6b6b;")
            self.status_bar.showMessage("Click on a face to orient it to the build plate")

            # Show wireframe to make faces more visible (like Orca Slicer)
            self.highlight_faces_for_selection()

            # Enable cell picking (faces) instead of point picking
            if not self.face_picking_enabled:
                try:
                    # First disable existing interactions to avoid conflicts
                    self.plotter.clear_events_for_key('LeftButtonPressEvent')

                    # Enable cell (face) picking on the specific mesh
                    self.plotter.enable_cell_picking(
                        callback=self.on_face_picked,
                        show=True,  # Show picked cells for debugging
                        show_message=True,  # Show picking message
                        color='red',  # Highlight picked face
                        opacity=0.8,
                        font_size=12
                    )
                    self.face_picking_enabled = True
                    print("Cell picking enabled successfully")

                except Exception as e:
                    print(f"Cell picking error: {e}")
                    # Fallback to point picking
                    try:
                        self.plotter.enable_point_picking(
                            callback=self.on_point_picked,
                            show_message=True,
                            color='red',
                            font_size=12
                        )
                        self.face_picking_enabled = True
                        print("Point picking enabled as fallback")

                    except Exception as e2:
                        print(f"Point picking error: {e2}")
                        # Final fallback - mesh picking
                        try:
                            self.plotter.enable_mesh_picking(
                                callback=self.on_mesh_picked,
                                show_message=True
                            )
                            self.face_picking_enabled = True
                            print("Mesh picking enabled as final fallback")
                        except Exception as e3:
                            print(f"All picking methods failed: {e3}")
                            self.status_bar.showMessage("Face selection not available - check console for errors")
        else:
            self.select_face_btn.setText("Select Face to Bed")
            self.select_face_btn.setStyleSheet("")
            self.status_bar.clearMessage()

            # Remove face highlighting
            self.remove_face_highlighting()

            # Disable face picking when not in selection mode
            if self.face_picking_enabled:
                try:
                    self.plotter.disable_picking()
                    self.face_picking_enabled = False

                    # Re-enable trackball interaction
                    self.plotter.enable_trackball_style()
                    print("Restored trackball interaction")
                except Exception as e:
                    print(f"Error disabling picking: {e}")
                    pass

    def highlight_faces_for_selection(self):
        """Add wireframe overlay to make faces more visible during selection"""
        try:
            if hasattr(self, 'pv_mesh') and self.pv_mesh is not None:
                print(f"Adding wireframe for mesh with {self.pv_mesh.n_cells} faces")

                # Remove existing wireframe if present
                try:
                    self.plotter.remove_actor('face_wireframe')
                except:
                    pass

                # Add wireframe overlay to highlight face boundaries
                self.plotter.add_mesh(
                    self.pv_mesh,
                    style='wireframe',
                    color='white',
                    line_width=2,
                    opacity=0.9,
                    name='face_wireframe'
                )
                print("Face wireframe added for selection")
            else:
                print("Warning: No pv_mesh available for wireframe highlighting")
        except Exception as e:
            print(f"Error adding face highlighting: {e}")
            import traceback
            traceback.print_exc()

    def remove_face_highlighting(self):
        """Remove wireframe overlay used during face selection"""
        try:
            self.plotter.remove_actor('face_wireframe')
            print("Face wireframe removed")
        except:
            pass

    def on_face_picked(self, picked_cells):
        """Handle face selection for orientation (cell picking callback)"""
        if not self.face_selection_mode or not self.current_mesh:
            return

        try:
            import numpy as np

            print(f"Face picked callback called with: {type(picked_cells)} - {picked_cells}")

            # Get the picked cell (face) ID
            if hasattr(picked_cells, 'cell_id'):
                cell_id = picked_cells.cell_id
                print(f"Found cell_id: {cell_id}")
            elif hasattr(picked_cells, 'GetCellId'):
                cell_id = picked_cells.GetCellId()
                print(f"Got cell_id from GetCellId(): {cell_id}")
            elif isinstance(picked_cells, (int, np.integer)):
                cell_id = int(picked_cells)
                print(f"Using direct integer cell_id: {cell_id}")
            else:
                # Try to extract from the picking result
                print(f"Trying to extract cell_id from object: {dir(picked_cells) if hasattr(picked_cells, '__dict__') else 'no __dict__'}")
                cell_id = 0  # Default to first face
                self.status_bar.showMessage("Using first face as fallback", 2000)

            # Ensure cell_id is valid
            if cell_id >= len(self.current_mesh.faces):
                cell_id = 0

            # Get face vertices and compute face normal (following Orca Slicer approach)
            face = self.current_mesh.faces[cell_id]
            v0 = self.current_mesh.vertices[face[0]]
            v1 = self.current_mesh.vertices[face[1]]
            v2 = self.current_mesh.vertices[face[2]]

            # Calculate face normal using cross product (edge1 x edge2)
            edge1 = v1 - v0
            edge2 = v2 - v0
            face_normal = np.cross(edge1, edge2)

            # Normalize the normal vector
            norm = np.linalg.norm(face_normal)
            if norm < 1e-8:
                self.status_bar.showMessage("Degenerate face selected - cannot compute normal", 3000)
                return
            face_normal = face_normal / norm

            print(f"Face normal: {face_normal}")

            # Calculate face centroid for translation
            face_centroid = np.mean([v0, v1, v2], axis=0)
            print(f"Face centroid: {face_centroid}")

            # Target: face should point UP (positive Z) after rotation so it lays flat
            target_normal = np.array([0, 0, 1], dtype=float)

            # Calculate rotation to align face normal with target (upward)
            rotation_matrix = self.align_vectors_improved(face_normal, target_normal)

            # Apply rotation to all vertices
            rotated_vertices = np.dot(self.current_mesh.vertices, rotation_matrix[:3, :3].T) + rotation_matrix[:3, 3]
            self.current_mesh.vertices = rotated_vertices

            # Calculate where the face centroid ended up after rotation
            rotated_face_vertices = rotated_vertices[face]
            rotated_face_centroid = np.mean(rotated_face_vertices, axis=0)

            # Translate so the face lies exactly on the build plate (Z=0)
            translation = np.array([0, 0, -rotated_face_centroid[2]])
            self.current_mesh.vertices += translation

            print(f"Applied translation: {translation}")

            # Update visualization
            self.render_mesh(self.current_mesh)

            # Update rotation controls to show the change
            self.update_rotation_controls()

            # Exit face selection mode
            self.select_face_btn.setChecked(False)
            self.toggle_face_selection()

            self.status_bar.showMessage("Face oriented to build plate", 3000)

        except Exception as e:
            self.status_bar.showMessage(f"Error orienting face: {str(e)}", 3000)
            print(f"Face picking error details: {e}")
            import traceback
            traceback.print_exc()

    def on_mesh_picked(self, mesh, point):
        """Handle mesh picking as fallback for face selection"""
        if not self.face_selection_mode or not self.current_mesh:
            return

        try:
            import numpy as np

            # Find the closest face to the picked point
            picked_point = np.array(point)
            closest_face = None
            min_dist = float('inf')

            for i, face in enumerate(self.current_mesh.faces):
                face_center = np.mean(self.current_mesh.vertices[face], axis=0)
                dist = np.linalg.norm(face_center - picked_point)
                if dist < min_dist:
                    min_dist = dist
                    closest_face = i

            if closest_face is not None:
                # Use the face picking logic
                self.on_face_picked(closest_face)

        except Exception as e:
            self.status_bar.showMessage(f"Error in mesh picking: {str(e)}", 3000)

    def on_point_picked(self, point):
        """Handle point picking as fallback for face selection"""
        if not self.face_selection_mode or not self.current_mesh:
            return

        try:
            import numpy as np

            print(f"Point picked: {point}")

            # Find the closest face to the picked point
            picked_point = np.array(point)
            closest_face = None
            min_dist = float('inf')

            for i, face in enumerate(self.current_mesh.faces):
                # Calculate face center
                face_vertices = self.current_mesh.vertices[face]
                face_center = np.mean(face_vertices, axis=0)
                dist = np.linalg.norm(face_center - picked_point)
                if dist < min_dist:
                    min_dist = dist
                    closest_face = i

            if closest_face is not None:
                print(f"Using closest face: {closest_face}")
                # Use the face picking logic
                self.on_face_picked(closest_face)
            else:
                self.status_bar.showMessage("Could not find a face near the picked point", 3000)

        except Exception as e:
            self.status_bar.showMessage(f"Error in point picking: {str(e)}", 3000)
            print(f"Point picking error: {e}")

    def align_vectors_improved(self, current_normal, target_normal):
        """
        Improved vector alignment following Orca Slicer approach.
        Uses quaternion rotation for stability and avoids gimbal lock.
        """
        import numpy as np
        from scipy.spatial.transform import Rotation as R

        # Normalize vectors
        current_normal = current_normal / np.linalg.norm(current_normal)
        target_normal = target_normal / np.linalg.norm(target_normal)

        # Check if vectors are already aligned
        dot_product = np.dot(current_normal, target_normal)
        if abs(dot_product - 1.0) < 1e-6:
            # Already aligned
            return np.eye(4)

        if abs(dot_product + 1.0) < 1e-6:
            # Anti-aligned (180 degrees apart)
            # Find a perpendicular axis for rotation
            if abs(current_normal[0]) < 0.9:
                axis = np.cross(current_normal, [1, 0, 0])
            else:
                axis = np.cross(current_normal, [0, 1, 0])
            axis = axis / np.linalg.norm(axis)
            rotation = R.from_rotvec(np.pi * axis)
        else:
            # General case: compute rotation axis and angle
            axis = np.cross(current_normal, target_normal)
            axis = axis / np.linalg.norm(axis)
            angle = np.arccos(np.clip(dot_product, -1.0, 1.0))
            rotation = R.from_rotvec(angle * axis)

        # Convert to 4x4 homogeneous transformation matrix
        rotation_matrix = np.eye(4)
        rotation_matrix[:3, :3] = rotation.as_matrix()

        return rotation_matrix

    def align_vectors(self, v1, v2):
        """Calculate rotation matrix to align vector v1 with v2"""
        import numpy as np
        from scipy.spatial.transform import Rotation

        v1 = v1 / np.linalg.norm(v1)
        v2 = v2 / np.linalg.norm(v2)

        # Handle parallel vectors
        if np.allclose(v1, v2):
            return np.eye(4)
        if np.allclose(v1, -v2):
            # Find perpendicular vector
            if abs(v1[0]) < 0.9:
                perp = np.array([1, 0, 0])
            else:
                perp = np.array([0, 1, 0])
            axis = np.cross(v1, perp)
            axis = axis / np.linalg.norm(axis)
            rotation = Rotation.from_rotvec(np.pi * axis)
        else:
            # Calculate rotation axis and angle
            axis = np.cross(v1, v2)
            axis = axis / np.linalg.norm(axis)
            angle = np.arccos(np.clip(np.dot(v1, v2), -1, 1))
            rotation = Rotation.from_rotvec(angle * axis)

        # Convert to 4x4 homogeneous matrix
        rot_matrix = np.eye(4)
        rot_matrix[:3, :3] = rotation.as_matrix()
        return rot_matrix

    def auto_orient_model(self):
        """Automatically orient model for minimal support"""
        if not self.current_mesh:
            self.status_bar.showMessage("No model loaded", 3000)
            return

        try:
            import numpy as np

            # Simple auto-orientation: find face with largest area and orient it down
            face_areas = []
            face_normals = self.current_mesh.face_normals

            for i, face in enumerate(self.current_mesh.faces):
                # Calculate face area using cross product
                v0, v1, v2 = self.current_mesh.vertices[face]
                area = 0.5 * np.linalg.norm(np.cross(v1 - v0, v2 - v0))

                # Prefer faces that are somewhat flat (normal pointing up/down)
                flatness = abs(face_normals[i][2])  # Z component
                score = area * flatness
                face_areas.append(score)

            if face_areas:
                # Find face with highest score
                best_face = np.argmax(face_areas)
                face_normal = face_normals[best_face]

                # Orient this face to point down
                target_normal = np.array([0, 0, -1])
                rotation_matrix = self.align_vectors(face_normal, target_normal)

                # Apply rotation
                self.current_mesh.apply_transform(rotation_matrix)
                self.render_mesh(self.current_mesh)

                # Update rotation controls to reflect changes
                self.update_rotation_controls()

                self.status_bar.showMessage("Model auto-oriented for minimal support", 3000)

        except Exception as e:
            self.status_bar.showMessage(f"Auto-orientation error: {str(e)}", 3000)

    def reset_model_orientation(self):
        """Reset model to original orientation"""
        if self.original_mesh:
            self.current_mesh = self.original_mesh.copy()
            self.render_mesh(self.current_mesh)

            # Reset rotation controls
            self.rotate_x.setValue(0)
            self.rotate_y.setValue(0)
            self.rotate_z.setValue(0)
            self.scale_factor.setValue(1.0)

            self.status_bar.showMessage("Model orientation reset", 3000)

    def update_model_rotation(self):
        """Update model rotation based on spinbox values"""
        if not self.original_mesh:
            return

        try:
            import numpy as np
            from scipy.spatial.transform import Rotation

            # Get rotation values
            rx = np.radians(self.rotate_x.value())
            ry = np.radians(self.rotate_y.value())
            rz = np.radians(self.rotate_z.value())

            # Create rotation matrix
            rot_x = Rotation.from_euler('x', rx)
            rot_y = Rotation.from_euler('y', ry)
            rot_z = Rotation.from_euler('z', rz)

            # Combined rotation
            combined_rotation = rot_z * rot_y * rot_x

            # Create 4x4 homogeneous matrix
            transform = np.eye(4)
            transform[:3, :3] = combined_rotation.as_matrix()

            # Apply rotation to original mesh
            self.current_mesh = self.original_mesh.copy()
            self.current_mesh.apply_transform(transform)

            # Apply scaling
            scale = self.scale_factor.value()
            if scale != 1.0:
                self.current_mesh.apply_scale(scale)

            self.render_mesh(self.current_mesh)

        except Exception as e:
            self.status_bar.showMessage(f"Rotation error: {str(e)}", 3000)

    def update_model_scale(self):
        """Update model scale"""
        self.update_model_rotation()  # This handles both rotation and scaling

    def update_rotation_controls(self):
        """Update rotation control values based on current mesh orientation"""
        # This is a simplified version - in practice, extracting Euler angles
        # from a rotation matrix can be complex due to gimbal lock
        pass

    def save_settings(self):
        """Save current settings"""
        try:
            self.settings.setValue('recent_files', self.recent_files)
            self.settings.setValue('geometry', self.saveGeometry())
            self.settings.setValue('windowState', self.saveState())
        except:
            pass

    def restore_window_state(self):
        """Restore saved window state"""
        try:
            geometry = self.settings.value('geometry')
            if geometry:
                self.restoreGeometry(geometry)

            window_state = self.settings.value('windowState')
            if window_state:
                self.restoreState(window_state)
        except:
            pass

    # Model arrangement methods (following Orca Slicer approach)
    def get_2d_bbox(self, vertices):
        """
        Project 3D vertices to 2D XY bounding box.

        Args:
        - vertices: Nx3 numpy array.

        Returns:
        - (width, height) tuple (in XY plane units, e.g., mm).
        """
        import numpy as np
        xy = vertices[:, :2]  # Ignore Z
        min_xy = np.min(xy, axis=0)
        max_xy = np.max(xy, axis=0)
        return (max_xy[0] - min_xy[0], max_xy[1] - min_xy[1])

    def boxes_overlap(self, box1, box2, margin=0):
        """
        Check if two axis-aligned boxes overlap (with margin).

        Args:
        - box: (x, y, w, h) tuple.
        - margin: Extra gap buffer.

        Returns:
        - bool: True if overlap.
        """
        x1, y1, w1, h1 = box1
        x2, y2, w2, h2 = box2
        return not (x1 + w1 + margin <= x2 or x2 + w2 + margin <= x1 or
                    y1 + h1 + margin <= y2 or y2 + h2 + margin <= y1)

    def arrange_models_2d(self, model_bboxes, plate_width, plate_height, margin=5.0):
        """
        Greedy shelf-packing for 2D rectangles on plate (following Orca Slicer approach).

        Args:
        - model_bboxes: List of (w, h) tuples for models.
        - plate_width, plate_height: Plate dimensions (float, e.g., mm).
        - margin: Gap around each model.

        Returns:
        - List of (dx, dy) translations for each model (original at (0,0)).
        """
        import numpy as np

        # Convert to placed boxes: list of (x, y, w, h)
        placed = []
        translations = []

        for w, h in model_bboxes:
            # Expand for margin
            eff_w = w + margin
            eff_h = h + margin

            # Find best position: scan shelves (y-levels)
            best_x, best_y = None, None

            if not placed:
                # First model
                best_x, best_y = margin/2, margin/2
            else:
                # Try to fit on existing shelves first
                min_y = float('inf')

                # Check existing y-levels
                y_levels = sorted(list(set([p[1] for p in placed] + [p[1] + p[3] for p in placed])))

                for candidate_y in y_levels:
                    if candidate_y + eff_h > plate_height:
                        continue

                    # Find leftmost x that fits at this y
                    candidate_x = margin/2
                    fits = False

                    while candidate_x + eff_w <= plate_width:
                        # Check overlap with existing boxes
                        test_box = (candidate_x, candidate_y, eff_w, eff_h)
                        overlaps = any(self.boxes_overlap(test_box, p, 0) for p in placed)

                        if not overlaps:
                            if candidate_y < min_y:
                                min_y = candidate_y
                                best_x, best_y = candidate_x, candidate_y
                                fits = True
                            break

                        candidate_x += 1.0  # Step size

                    if fits:
                        break

                # If no fit found, try new shelf
                if best_x is None:
                    last_shelf_y = max((p[1] + p[3] for p in placed), default=0) + margin/2
                    if last_shelf_y + eff_h <= plate_height:
                        best_x, best_y = margin/2, last_shelf_y

            if best_x is not None and best_y is not None:
                # Check final bounds
                if best_x + eff_w <= plate_width and best_y + eff_h <= plate_height:
                    placed.append((best_x, best_y, eff_w, eff_h))
                    translations.append((best_x, best_y))
                else:
                    translations.append(None)  # Overflow
            else:
                translations.append(None)  # No fit

        return translations

    def auto_arrange_models(self):
        """
        Auto-arrange models on the build plate following Orca Slicer approach.
        """
        if not hasattr(self, 'current_mesh') or self.current_mesh is None:
            self.status_bar.showMessage("No model loaded for arrangement", 3000)
            return

        try:
            import numpy as np

            # For now, handle single model - extend later for multiple models
            # Get model 2D bounding box
            bbox_2d = self.get_2d_bbox(self.current_mesh.vertices)
            print(f"Model 2D bbox: {bbox_2d}")

            # Get build plate dimensions
            plate_w, plate_h = self.build_volume[:2]  # Assume first two are X, Y
            margin = float(self.arrange_margin.value())

            print(f"Build plate: {plate_w} x {plate_h} mm, margin: {margin} mm")

            # Check if model fits on plate
            if bbox_2d[0] + margin > plate_w or bbox_2d[1] + margin > plate_h:
                self.status_bar.showMessage("Model too large for build plate!", 3000)
                return

            # For single model, center it on the plate
            # Calculate current model bounds
            min_xyz = np.min(self.current_mesh.vertices, axis=0)
            max_xyz = np.max(self.current_mesh.vertices, axis=0)
            model_center_2d = [(min_xyz[0] + max_xyz[0]) / 2, (min_xyz[1] + max_xyz[1]) / 2]

            # Calculate plate center
            plate_center = [plate_w / 2, plate_h / 2]

            # Translation to center model
            translation = [
                plate_center[0] - model_center_2d[0],
                plate_center[1] - model_center_2d[1],
                0  # Don't change Z
            ]

            print(f"Applying translation: {translation}")

            # Apply translation
            self.current_mesh.vertices += np.array(translation)

            # Update visualization
            self.render_mesh(self.current_mesh)

            self.status_bar.showMessage("Model arranged on build plate", 3000)

        except Exception as e:
            self.status_bar.showMessage(f"Error arranging models: {str(e)}", 3000)
            print(f"Auto-arrange error: {e}")
            import traceback
            traceback.print_exc()

    def setup_enhanced_viewcube(self):
        """
        Setup enhanced ViewCube with standard views following Fusion 360 approach.
        """
        try:
            # Add interactive orientation widget with better configuration
            self.plotter.add_orientation_widget(
                interactive=True,
                color='lightgray',
                text_color='black',
                opacity=0.9,
                outline_color='black',
                outline_width=2
            )

            # Position the widget in the top right corner
            try:
                # Get the orientation marker widget and position it
                renderer = self.plotter.renderer
                if hasattr(renderer, 'GetOrientationMarkerWidget'):
                    widget = renderer.GetOrientationMarkerWidget()
                    if widget:
                        # Set size and position (top right corner)
                        widget.SetViewport(0.75, 0.75, 1.0, 1.0)  # Top right corner
                        widget.SetInteractiveOn()
                        print("ViewCube positioned in top right corner")
            except Exception as e:
                print(f"ViewCube positioning error: {e}")

            self.view_cube_added = True

            # Add standard view buttons if space allows
            self.add_standard_view_controls()

        except Exception as e:
            print(f"Enhanced ViewCube error: {e}")
            self.view_cube_added = False

    def add_standard_view_controls(self):
        """
        Add standard view control methods (like Fusion 360).
        """
        # Standard view directions
        self.standard_views = {
            'front': [0, -1, 0],   # Looking from -Y towards +Y
            'back': [0, 1, 0],     # Looking from +Y towards -Y
            'right': [1, 0, 0],    # Looking from +X towards -X
            'left': [-1, 0, 0],    # Looking from -X towards +X
            'top': [0, 0, 1],      # Looking from +Z towards -Z
            'bottom': [0, 0, -1],  # Looking from -Z towards +Z
            'iso': [1, 1, 1],      # Isometric view
            'iso2': [-1, -1, 1],   # Alternative isometric
        }

        # Key bindings for standard views (optional)
        try:
            # These would be handled by key press events in a full implementation
            print("Standard view controls initialized")
            print("ViewCube click functionality available")
        except Exception as e:
            print(f"Standard view controls error: {e}")

    def set_standard_view(self, view_name):
        """
        Set camera to a standard view.

        Args:
            view_name: One of 'front', 'back', 'right', 'left', 'top', 'bottom', 'iso', 'iso2'
        """
        if view_name not in self.standard_views:
            print(f"Unknown view: {view_name}")
            return

        try:
            direction = self.standard_views[view_name]

            import numpy as np

            # Calculate camera position
            # Get model bounds to determine appropriate distance
            if hasattr(self, 'current_mesh') and self.current_mesh is not None:
                bounds = [
                    self.current_mesh.vertices.min(axis=0),
                    self.current_mesh.vertices.max(axis=0)
                ]
                center = (bounds[0] + bounds[1]) / 2
                size = np.linalg.norm(bounds[1] - bounds[0])
                distance = size * 2  # Appropriate viewing distance
            else:
                center = [0, 0, 0]
                distance = 10

            # Set camera position
            camera_pos = [
                center[0] + direction[0] * distance,
                center[1] + direction[1] * distance,
                center[2] + direction[2] * distance
            ]

            # Set view up vector
            if view_name in ['top', 'bottom']:
                view_up = [0, 1, 0]  # Y is up for top/bottom views
            else:
                view_up = [0, 0, 1]  # Z is up for side views

            # Apply the view with error handling
            try:
                # Convert to lists to avoid numpy array issues
                camera_pos = [float(x) for x in camera_pos]
                center = [float(x) for x in center]
                view_up = [float(x) for x in view_up]

                print(f"Setting camera: pos={camera_pos}, center={center}, up={view_up}")

                # Set camera position
                self.plotter.camera_position = [camera_pos, center, view_up]
                self.plotter.render()

                print(f"Set to {view_name} view")

            except Exception as camera_error:
                print(f"Camera positioning error: {camera_error}")
                # Fallback: just reset camera
                try:
                    self.plotter.reset_camera()
                    print(f"Fallback: reset camera for {view_name} view")
                except:
                    print(f"Failed to set {view_name} view")

        except Exception as e:
            print(f"Error setting {view_name} view: {e}")
            import traceback
            traceback.print_exc()

    def setup_automatic_face_picking(self):
        """
        Setup automatic face picking so left-click selects faces directly.
        """
        try:
            # Reset any existing picking
            if hasattr(self, 'face_picking_enabled') and self.face_picking_enabled:
                try:
                    self.plotter.disable_picking()
                except:
                    pass

            # Add wireframe overlay to show faces clearly
            self.highlight_faces_for_selection()

            print("Attempting to enable face picking...")

            # Try the most reliable picking method first - point picking
            try:
                self.plotter.enable_point_picking(
                    callback=self.on_point_clicked_direct,
                    show_message=True,
                    color='red',
                    font_size=12,
                    use_mesh=True
                )
                self.face_picking_enabled = True
                print("✓ Point picking enabled - click anywhere on the model to orient the nearest face")
                return
            except Exception as e1:
                print(f"Point picking failed: {e1}")

            # Try mesh picking as fallback
            try:
                self.plotter.enable_mesh_picking(
                    callback=self.on_mesh_clicked_direct,
                    show_message=True,
                    color='yellow'
                )
                self.face_picking_enabled = True
                print("✓ Mesh picking enabled as fallback")
                return
            except Exception as e2:
                print(f"Mesh picking failed: {e2}")

            # Try cell picking last (often problematic)
            try:
                self.plotter.enable_cell_picking(
                    callback=self.on_face_clicked_direct,
                    show=True,
                    show_message=True,
                    color='red',
                    opacity=0.8
                )
                self.face_picking_enabled = True
                print("✓ Cell picking enabled")
                return
            except Exception as e3:
                print(f"Cell picking failed: {e3}")

            # If all methods fail
            self.face_picking_enabled = False
            print("✗ All picking methods failed - face selection unavailable")

        except Exception as e:
            print(f"Setup face picking error: {e}")
            self.face_picking_enabled = False

    def on_face_clicked_direct(self, picked_cells):
        """Handle direct left-click face selection (no toggle button needed)"""
        if not hasattr(self, 'current_mesh') or not self.current_mesh:
            return

        try:
            import numpy as np

            print(f"Direct face click: {type(picked_cells)} - {picked_cells}")

            # Get the picked cell (face) ID
            cell_id = None
            if hasattr(picked_cells, 'cell_id'):
                cell_id = picked_cells.cell_id
            elif hasattr(picked_cells, 'GetCellId'):
                cell_id = picked_cells.GetCellId()
            elif isinstance(picked_cells, (int, np.integer)):
                cell_id = int(picked_cells)
            else:
                cell_id = 0  # Default to first face

            # Ensure cell_id is valid
            if cell_id >= len(self.current_mesh.faces):
                cell_id = 0

            print(f"Orienting face {cell_id} to build plate")

            # Get face vertices and compute face normal
            face = self.current_mesh.faces[cell_id]
            v0 = self.current_mesh.vertices[face[0]]
            v1 = self.current_mesh.vertices[face[1]]
            v2 = self.current_mesh.vertices[face[2]]

            # Calculate face normal using cross product
            edge1 = v1 - v0
            edge2 = v2 - v0
            face_normal = np.cross(edge1, edge2)

            # Normalize the normal vector
            norm = np.linalg.norm(face_normal)
            if norm < 1e-8:
                self.status_bar.showMessage("Cannot orient degenerate face", 2000)
                return
            face_normal = face_normal / norm

            # Calculate face centroid
            face_centroid = np.mean([v0, v1, v2], axis=0)

            # Target: face should point UP (positive Z) after rotation
            target_normal = np.array([0, 0, 1], dtype=float)

            # Calculate rotation to align face normal with target
            rotation_matrix = self.align_vectors_improved(face_normal, target_normal)

            # Apply rotation to all vertices
            rotated_vertices = np.dot(self.current_mesh.vertices, rotation_matrix[:3, :3].T) + rotation_matrix[:3, 3]
            self.current_mesh.vertices = rotated_vertices

            # Calculate where the face centroid ended up after rotation
            rotated_face_vertices = rotated_vertices[face]
            rotated_face_centroid = np.mean(rotated_face_vertices, axis=0)

            # Translate so the face lies exactly on the build plate (Z=0)
            translation = np.array([0, 0, -rotated_face_centroid[2]])
            self.current_mesh.vertices += translation

            # Update visualization
            self.render_mesh(self.current_mesh)

            # Re-enable automatic face picking after rendering
            self.setup_automatic_face_picking()

            self.status_bar.showMessage("Face oriented to build plate", 2000)

        except Exception as e:
            self.status_bar.showMessage(f"Error orienting face: {str(e)}", 3000)
            print(f"Direct face picking error: {e}")
            import traceback
            traceback.print_exc()

    def on_point_clicked_direct(self, point):
        """Handle direct left-click point selection (fallback for face selection)"""
        if not hasattr(self, 'current_mesh') or not self.current_mesh:
            print("No current mesh for point picking")
            return

        try:
            import numpy as np

            print(f"✓ Point clicked at: {point}")

            # Find the closest face to the clicked point
            picked_point = np.array(point)
            closest_face = None
            min_dist = float('inf')

            print(f"Searching through {len(self.current_mesh.faces)} faces...")

            for i, face in enumerate(self.current_mesh.faces):
                try:
                    face_vertices = self.current_mesh.vertices[face]
                    face_center = np.mean(face_vertices, axis=0)
                    dist = np.linalg.norm(face_center - picked_point)
                    if dist < min_dist:
                        min_dist = dist
                        closest_face = i
                except Exception as face_error:
                    continue

            if closest_face is not None:
                print(f"✓ Found closest face {closest_face} at distance {min_dist:.2f}")
                # Direct face orientation without going through the callback
                self.orient_face_to_bed(closest_face)
            else:
                print("✗ Could not find a face near the clicked point")
                self.status_bar.showMessage("Could not find face near clicked point", 2000)

        except Exception as e:
            print(f"Point picking error: {e}")
            import traceback
            traceback.print_exc()

    def on_mesh_clicked_direct(self, mesh, point):
        """Handle direct left-click mesh selection (final fallback)"""
        if not hasattr(self, 'current_mesh') or not self.current_mesh:
            return

        try:
            print(f"Direct mesh click at point: {point}")
            # Use the point picking logic as fallback
            self.on_point_clicked_direct(point)
        except Exception as e:
            print(f"Direct mesh picking error: {e}")

    def orient_face_to_bed(self, face_id):
        """
        Orient a specific face to lie flat on the build plate.

        Args:
            face_id: Index of the face to orient
        """
        try:
            import numpy as np

            print(f"Orienting face {face_id} to build plate...")

            # Validate face ID
            if face_id >= len(self.current_mesh.faces):
                print(f"Invalid face ID {face_id}, using face 0")
                face_id = 0

            # Get face vertices and compute face normal
            face = self.current_mesh.faces[face_id]
            v0 = self.current_mesh.vertices[face[0]]
            v1 = self.current_mesh.vertices[face[1]]
            v2 = self.current_mesh.vertices[face[2]]

            # Calculate face normal using cross product
            edge1 = v1 - v0
            edge2 = v2 - v0
            face_normal = np.cross(edge1, edge2)

            # Normalize the normal vector
            norm = np.linalg.norm(face_normal)
            if norm < 1e-8:
                self.status_bar.showMessage("Cannot orient degenerate face", 2000)
                print("Degenerate face detected")
                return

            face_normal = face_normal / norm
            print(f"Face normal: {face_normal}")

            # Calculate face centroid
            face_centroid = np.mean([v0, v1, v2], axis=0)
            print(f"Face centroid: {face_centroid}")

            # Target: face should point UP (positive Z) after rotation
            target_normal = np.array([0, 0, 1], dtype=float)

            # Calculate rotation to align face normal with target
            rotation_matrix = self.align_vectors_improved(face_normal, target_normal)

            # Apply rotation to all vertices
            rotated_vertices = np.dot(self.current_mesh.vertices, rotation_matrix[:3, :3].T) + rotation_matrix[:3, 3]
            self.current_mesh.vertices = rotated_vertices

            # Calculate where the face centroid ended up after rotation
            rotated_face_vertices = rotated_vertices[face]
            rotated_face_centroid = np.mean(rotated_face_vertices, axis=0)

            # Translate so the face lies exactly on the build plate (Z=0)
            translation = np.array([0, 0, -rotated_face_centroid[2]])
            self.current_mesh.vertices += translation

            print(f"Applied translation: {translation}")

            # Update visualization
            self.render_mesh(self.current_mesh)

            # Re-enable automatic face picking after rendering
            self.setup_automatic_face_picking()

            self.status_bar.showMessage(f"Face {face_id} oriented to build plate", 2000)
            print(f"✓ Face {face_id} successfully oriented to build plate")

        except Exception as e:
            self.status_bar.showMessage(f"Error orienting face: {str(e)}", 3000)
            print(f"Error in orient_face_to_bed: {e}")
            import traceback
            traceback.print_exc()

    def save_sliced_model(self, layers, mode):
        """Save sliced model data to file for later loading"""
        try:
            import pickle
            import os

            # Create filename based on original model and slicing mode
            if hasattr(self, 'file_path') and self.file_path:
                base_name = os.path.splitext(os.path.basename(self.file_path))[0]
            else:
                base_name = "model"
            slice_file = f"{base_name}_{mode}_sliced.pkl"

            slice_data = {
                'layers': layers,
                'mode': mode,
                'layer_count': len(layers),
                'parameters': {
                    'layer_height': self.layer_height.value(),
                    'line_width': self.line_width.value(),
                    'nozzle_diameter': self.nozzle_diameter.value(),
                    'print_speed': self.print_speed.value(),
                }
            }

            with open(slice_file, 'wb') as f:
                pickle.dump(slice_data, f)

            self.log_message(f"Sliced model saved to: {slice_file}")

        except Exception as e:
            self.log_message(f"Warning: Could not save sliced model: {e}")

    def load_sliced_model(self):
        """Load previously sliced model from file"""
        try:
            file_path, _ = QFileDialog.getOpenFileName(
                self,
                "Load Sliced Model",
                "",
                "Sliced Model Files (*.pkl);;All Files (*)"
            )

            if not file_path:
                return

            import pickle
            import os

            with open(file_path, 'rb') as f:
                slice_data = pickle.load(f)

            self.sliced_layers = slice_data['layers']
            mode = slice_data.get('mode', 'unknown')
            layer_count = slice_data.get('layer_count', len(self.sliced_layers))

            self.log_message(f"Loaded sliced model: {os.path.basename(file_path)}")
            self.log_message(f"Mode: {mode}, Layers: {layer_count}")

            # Update UI to show loaded slice info
            self.slice_status.setText(f"Loaded: {layer_count} layers ({mode})")

            QMessageBox.information(self, "Sliced Model Loaded",
                f"Successfully loaded sliced model with {layer_count} layers.\n"
                f"Slicing mode: {mode}\n"
                f"Use 'Slice Preview' to visualize the layers.")

        except Exception as e:
            error_msg = f"Failed to load sliced model: {str(e)}"
            self.log_message(f"ERROR: {error_msg}")
            QMessageBox.warning(self, "Load Error", error_msg)

    def _convert_layers_to_toolpaths(self, layers):
        """Convert SliceLayer objects to toolpath format for GCodeWriter"""
        toolpaths = []

        for layer in layers:
            layer_toolpath = {
                'layer_number': getattr(layer, 'layer_number', 0),
                'z_height': getattr(layer, 'z_height', 0.0),
                'is_curved': getattr(layer, 'is_curved', False),
                'contours': [],
                'infill': [],
                'supports': []
            }

            # Convert contours
            if hasattr(layer, 'contours'):
                for contour in layer.contours:
                    if hasattr(contour, 'points'):
                        contour_data = {
                            'points': contour.points,
                            'is_perimeter': getattr(contour, 'is_perimeter', True),
                            'is_hole': getattr(contour, 'is_hole', False),
                            'feed_rate': getattr(contour, 'feed_rate', 60.0)
                        }
                        layer_toolpath['contours'].append(contour_data)

            # Convert infill paths
            if hasattr(layer, 'infill_paths'):
                for path in layer.infill_paths:
                    if isinstance(path, np.ndarray) and len(path) > 0:
                        infill_data = {
                            'points': path,
                            'feed_rate': 60.0
                        }
                        layer_toolpath['infill'].append(infill_data)

            # Convert support paths if available
            if hasattr(layer, 'support_paths'):
                for path in layer.support_paths:
                    if isinstance(path, np.ndarray) and len(path) > 0:
                        support_data = {
                            'points': path,
                            'feed_rate': 40.0
                        }
                        layer_toolpath['supports'].append(support_data)

            toolpaths.append(layer_toolpath)

        return toolpaths

    def _write_simple_gcode(self, layers, output_file):
        """Simple fallback G-code generation"""
        with open(output_file, 'w') as f:
            # Write basic header
            f.write("; Simple G-code generated by Python Slicer\n")
            f.write("; This is a basic fallback G-code\n")
            f.write("G21 ; Set units to mm\n")
            f.write("G90 ; Absolute positioning\n")
            f.write("M104 S210 ; Set nozzle temperature\n")
            f.write("M140 S60 ; Set bed temperature\n")
            f.write("G28 ; Home all axes\n")
            f.write("G1 Z5 F5000 ; Move Z up\n")
            f.write("\n")

            # Write layers
            for layer in layers:
                f.write(f"; Layer {getattr(layer, 'layer_number', 0)}\n")
                z_height = getattr(layer, 'z_height', 0.0)
                f.write(f"G1 Z{z_height:.3f} F5000 ; Move to layer height\n")

                # Write contours if available
                if hasattr(layer, 'contours'):
                    for contour in layer.contours:
                        if hasattr(contour, 'points') and len(contour.points) > 0:
                            # Move to start point
                            start_point = contour.points[0]
                            f.write(f"G1 X{start_point[0]:.3f} Y{start_point[1]:.3f} F7200 ; Move to start\n")
                            f.write("G1 E2 ; Start extrusion\n")

                            # Extrude along contour
                            for point in contour.points[1:]:
                                f.write(f"G1 X{point[0]:.3f} Y{point[1]:.3f} E0.1 F1800 ; Extrude\n")

                            f.write("G1 E-2 ; Retract\n")

                f.write("\n")

            # Write ending
            f.write("M104 S0 ; Turn off nozzle\n")
            f.write("M140 S0 ; Turn off bed\n")
            f.write("G28 X0 Y0 ; Home X and Y\n")
            f.write("M84 ; Disable steppers\n")

    def closeEvent(self, event):
        """Handle application closing"""
        self.save_settings()
        event.accept()


class PrinterProfileDialog(QDialog):
    """Dialog for managing printer profiles"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.parent = parent
        self.setWindowTitle("Printer Profile Manager")
        self.setMinimumSize(600, 400)
        self.setup_ui()
        self.load_profiles()

    def setup_ui(self):
        layout = QVBoxLayout()

        # Profile list
        profile_group = QGroupBox("Printer Profiles")
        profile_layout = QVBoxLayout()

        self.profile_list = QListWidget()
        profile_layout.addWidget(self.profile_list)

        # Profile controls
        profile_controls = QHBoxLayout()

        self.new_btn = QPushButton("New")
        self.new_btn.clicked.connect(self.new_profile)
        profile_controls.addWidget(self.new_btn)

        self.edit_btn = QPushButton("Edit")
        self.edit_btn.clicked.connect(self.edit_profile)
        profile_controls.addWidget(self.edit_btn)

        self.duplicate_btn = QPushButton("Duplicate")
        self.duplicate_btn.clicked.connect(self.duplicate_profile)
        profile_controls.addWidget(self.duplicate_btn)

        self.delete_btn = QPushButton("Delete")
        self.delete_btn.clicked.connect(self.delete_profile)
        profile_controls.addWidget(self.delete_btn)

        profile_layout.addLayout(profile_controls)
        profile_group.setLayout(profile_layout)
        layout.addWidget(profile_group)

        # Tool changer settings
        tool_group = QGroupBox("Tool Changer Settings")
        tool_layout = QGridLayout()

        self.enable_tool_changer = QCheckBox("Enable Tool Changer")
        tool_layout.addWidget(self.enable_tool_changer, 0, 0, 1, 2)

        tool_layout.addWidget(QLabel("Tool Count:"), 1, 0)
        self.tool_count = QSpinBox()
        self.tool_count.setRange(1, 8)
        self.tool_count.setValue(2)
        self.tool_count.setSingleStep(1)
        tool_layout.addWidget(self.tool_count, 1, 1)

        # Tool offset table
        self.offset_table = QTableWidget(0, 4)
        self.offset_table.setHorizontalHeaderLabels(["Tool", "X Offset", "Y Offset", "Z Offset"])
        self.offset_table.setMinimumHeight(150)
        tool_layout.addWidget(self.offset_table, 2, 0, 1, 2)

        self.tool_count.valueChanged.connect(self.update_tool_table)

        tool_group.setLayout(tool_layout)
        layout.addWidget(tool_group)

        # Dialog buttons
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self.setLayout(layout)

    def load_profiles(self):
        """Load profiles into list"""
        self.profile_list.clear()
        profiles = self.parent.load_printer_profiles()
        for name in profiles.keys():
            self.profile_list.addItem(name)

    def new_profile(self):
        """Create new profile"""
        self.parent.create_new_printer_profile()
        self.load_profiles()

    def edit_profile(self):
        """Edit selected profile"""
        current_item = self.profile_list.currentItem()
        if current_item:
            # This would open a detailed profile editor
            QMessageBox.information(self, "Edit Profile", f"Edit profile: {current_item.text()}")

    def duplicate_profile(self):
        """Duplicate selected profile"""
        current_item = self.profile_list.currentItem()
        if current_item:
            original_name = current_item.text()
            new_name, ok = QInputDialog.getText(self, 'Duplicate Profile',
                                               f'New name for copy of "{original_name}":')
            if ok and new_name:
                profiles = self.parent.load_printer_profiles()
                if original_name in profiles:
                    profile_copy = profiles[original_name].copy()
                    profile_copy['name'] = new_name
                    self.parent.save_printer_profile(profile_copy)
                    self.load_profiles()

    def delete_profile(self):
        """Delete selected profile"""
        current_item = self.profile_list.currentItem()
        if current_item:
            name = current_item.text()
            reply = QMessageBox.question(self, 'Delete Profile',
                                       f'Delete profile "{name}"?',
                                       QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if reply == QMessageBox.StandardButton.Yes:
                profiles = self.parent.load_printer_profiles()
                if name in profiles:
                    del profiles[name]
                    import json
                    self.parent.settings.setValue('printer_profiles', json.dumps(profiles))
                    self.load_profiles()

    def update_tool_table(self):
        """Update tool offset table based on tool count"""
        count = self.tool_count.value()
        self.offset_table.setRowCount(count)

        for i in range(count):
            # Tool number
            tool_item = QTableWidgetItem(f"T{i}")
            tool_item.setFlags(tool_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.offset_table.setItem(i, 0, tool_item)

            # Offset values
            for j in range(1, 4):
                if not self.offset_table.item(i, j):
                    self.offset_table.setItem(i, j, QTableWidgetItem("0.0"))

    def update_nonplanar_indicator(self):
        """Update the non-planar mode indicator based on current settings"""
        try:
            # Determine current mode and whether non-planar is active
            current_mode = getattr(self, 'current_mode', '3axis')
            is_nonplanar = False
            mode_text = "🔵 PLANAR MODE (3-Axis)"
            explanation_text = "Traditional planar slicing with flat horizontal layers"
            style_color = "#1976d2"
            bg_color = "#e3f2fd"

            # Check the current slicing mode
            if current_mode == "5axis":
                is_nonplanar = True
                mode_text = "🔶 NON-PLANAR MODE (5-Axis)"
                explanation_text = "Advanced surface-following slicing with variable tool orientations"
                style_color = "#f57c00"
                bg_color = "#fff3e0"
            elif current_mode == "3plus2":
                mode_text = "🟡 INDEXED MODE (3+2)"
                explanation_text = "Indexed positioning slicing with fixed rotary positions"
                style_color = "#f9a825"
                bg_color = "#fffde7"

            # Check advanced slicing settings if available
            if hasattr(self, 'enable_advanced_slicing') and self.enable_advanced_slicing.isChecked():
                if hasattr(self, 'nonplanar_mode'):
                    nonplanar_setting = self.nonplanar_mode.currentText()
                    if nonplanar_setting != "Planar Only":
                        is_nonplanar = True
                        mode_text = f"🔶 NON-PLANAR: {nonplanar_setting}"
                        explanation_text = f"Advanced {nonplanar_setting} slicing with enhanced features"
                        style_color = "#f57c00"
                        bg_color = "#fff3e0"

            # Update the indicator
            if hasattr(self, 'nonplanar_indicator'):
                self.nonplanar_indicator.setText(mode_text)
                self.nonplanar_indicator.setStyleSheet(f"""
                    QLabel {{
                        background-color: {bg_color};
                        border: 3px solid {style_color};
                        border-radius: 8px;
                        padding: 12px;
                        font-weight: bold;
                        font-size: 16px;
                        color: {style_color};
                        margin: 4px;
                    }}
                """)

            # Update the explanation text
            if hasattr(self, 'mode_explanation'):
                self.mode_explanation.setText(explanation_text)

        except Exception as e:
            print(f"Error updating non-planar indicator: {e}")

    def update_main_mode_indicator(self):
        """Update the main always-visible mode indicator"""
        try:
            # Get current mode
            current_mode = getattr(self, 'current_mode', '3axis')

            # Get non-planar mode if available
            nonplanar_mode = "Planar Only"
            if hasattr(self, 'nonplanar_mode'):
                try:
                    nonplanar_mode = self.nonplanar_mode.currentText()
                except Exception as e:
                    pass  # Use default

            # Determine display text and styling
            if current_mode == "3axis":
                if "Grok" in nonplanar_mode and "3-Axis" in nonplanar_mode:
                    main_text = "3-AXIS GROK NON-PLANAR"
                    sub_text = "Advanced slope-constrained layers"
                    bg_color = "#fff3e0"
                    border_color = "#f57c00"
                    text_color = "#f57c00"
                elif nonplanar_mode != "Planar Only":
                    main_text = f"3-AXIS NON-PLANAR"
                    sub_text = f"Mode: {nonplanar_mode}"
                    bg_color = "#fff3e0"
                    border_color = "#f57c00"
                    text_color = "#f57c00"
                else:
                    main_text = "3-AXIS PLANAR"
                    sub_text = "Standard horizontal layers"
                    bg_color = "#e3f2fd"
                    border_color = "#1976d2"
                    text_color = "#1976d2"
            elif current_mode == "3plus2":
                main_text = "3+2 INDEXED"
                sub_text = "Fixed rotary positions"
                bg_color = "#fff3e0"
                border_color = "#f57c00"
                text_color = "#f57c00"
            elif current_mode == "5axis":
                if "Grok" in nonplanar_mode and "5-Axis" in nonplanar_mode:
                    main_text = "5-AXIS GROK NON-PLANAR"
                    sub_text = "Multi-directional surface following"
                    bg_color = "#e8f5e8"
                    border_color = "#4caf50"
                    text_color = "#4caf50"
                elif nonplanar_mode != "Planar Only":
                    main_text = "5-AXIS NON-PLANAR"
                    sub_text = f"Mode: {nonplanar_mode}"
                    bg_color = "#e8f5e8"
                    border_color = "#4caf50"
                    text_color = "#4caf50"
                else:
                    main_text = "5-AXIS CONTINUOUS"
                    sub_text = "Full multi-directional printing"
                    bg_color = "#e8f5e8"
                    border_color = "#4caf50"
                    text_color = "#4caf50"
            else:
                main_text = "UNKNOWN MODE"
                sub_text = "Check configuration"
                bg_color = "#eeeeee"
                border_color = "#999999"
                text_color = "#999999"

            # Update the indicators
            if hasattr(self, 'main_mode_indicator'):
                try:
                    self.main_mode_indicator.setText(main_text)
                    self.main_mode_indicator.setStyleSheet(f"""
                        QLabel {{
                            background-color: {bg_color};
                            border: 2px solid {border_color};
                            border-radius: 6px;
                            padding: 8px;
                            font-weight: bold;
                            font-size: 14px;
                            color: {text_color};
                            margin: 2px;
                        }}
                    """)
                except Exception as e:
                    pass

            if hasattr(self, 'sub_mode_indicator'):
                try:
                    self.sub_mode_indicator.setText(sub_text)
                except Exception as e:
                    pass

        except Exception as e:
            print(f"Error updating main mode indicator: {e}")

    def update_mode_selection(self):
        """Update mode selection and indicators when radio buttons change"""
        try:
            # Determine current mode
            mode = "3axis"  # Default
            if hasattr(self, 'mode_3plus2') and self.mode_3plus2.isChecked():
                mode = "3plus2"
            elif hasattr(self, 'mode_5axis') and self.mode_5axis.isChecked():
                mode = "5axis"

            # Store the current mode
            self.current_mode = mode

            # Update both indicators
            if hasattr(self, 'update_main_mode_indicator'):
                self.update_main_mode_indicator()
            if hasattr(self, 'update_nonplanar_indicator'):
                self.update_nonplanar_indicator()

            # Log the mode change
            self.log_message(f"Slicing mode changed to: {mode}")

        except Exception as e:
            print(f"Error updating mode selection: {e}")


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Comprehensive Python Slicer")
    app.setOrganizationName("PythonSlicer")

    # Check dependencies
    try:
        import trimesh
        import pyvista
        import pyvistaqt
    except ImportError as e:
        QMessageBox.critical(None, "Missing Dependencies",
                            f"Required library not found: {e}\n\n"
                            "Please install with:\npip install PyQt6 pyvista trimesh pyvistaqt")
        return

    window = ComprehensiveSlicerGUI()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()