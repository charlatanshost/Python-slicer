#!/usr/bin/env python3
"""
Clean 5-Axis Slicer GUI
=======================

Streamlined professional interface focused on 5-axis slicing workflow.
"""

import sys
import os
import json
import numpy as np
import trimesh
from pathlib import Path

# Safe graphics imports with OpenGL context fixes
SAFE_MODE = os.environ.get('SAFE_MODE', '0') == '1'

if not SAFE_MODE:
    try:
        # Set environment variables for better Windows OpenGL compatibility
        os.environ.setdefault('PYVISTA_USE_PANEL', '0')
        os.environ.setdefault('VTK_SILENCE_GET_VOID_POINTER_WARNINGS', '1')

        import pyvista as pv

        # Use software rendering for better Windows compatibility
        pv.start_xvfb()  # This enables off-screen rendering on Windows too
        pv.set_plot_theme("default")
        pv.global_theme.background = 'white'

        # Try to enable software rendering to avoid OpenGL issues
        try:
            pv.global_theme.renderer.use_fxaa = False
            print("PyVista initialized with software rendering for Windows compatibility")
        except:
            print("PyVista initialized with default rendering")

        HAS_PYVISTA = True
    except ImportError:
        HAS_PYVISTA = False
    except Exception as e:
        print(f"PyVista initialization warning: {e}")
        HAS_PYVISTA = False
else:
    HAS_PYVISTA = False

from PyQt6.QtWidgets import (QApplication, QMainWindow, QPushButton, QVBoxLayout,
                            QWidget, QFileDialog, QStatusBar, QProgressBar, QMessageBox,
                            QHBoxLayout, QTabWidget, QLabel, QSpinBox, QDoubleSpinBox,
                            QGroupBox, QFormLayout, QCheckBox, QComboBox, QTextEdit,
                            QSplitter, QGridLayout, QRadioButton, QButtonGroup,
                            QFrame, QSlider, QScrollArea)
from PyQt6.QtCore import QThread, pyqtSignal, Qt, QTimer, QSettings
from PyQt6.QtGui import QFont, QPalette, QColor, QAction

# PyVista Qt integration with enhanced Windows compatibility
if HAS_PYVISTA:
    try:
        # Force software OpenGL for Windows compatibility
        os.environ['QT_OPENGL'] = 'software'
        os.environ['MESA_GL_VERSION_OVERRIDE'] = '3.3'

        from pyvistaqt import QtInteractor

        # Configure QtInteractor for Windows
        class SafeQtInteractor(QtInteractor):
            def __init__(self, parent=None, **kwargs):
                # Set safe defaults for Windows
                kwargs.setdefault('auto_update', True)
                kwargs.setdefault('line_smoothing', False)
                kwargs.setdefault('point_smoothing', False)
                kwargs.setdefault('polygon_smoothing', False)
                super().__init__(parent, **kwargs)

                # Additional Windows-specific configurations
                try:
                    self.interactor.SetDesiredUpdateRate(15)  # Lower update rate
                    self.interactor.SetStillUpdateRate(0.5)   # Lower still rate
                except:
                    pass

        QtInteractor = SafeQtInteractor
        HAS_QTINTERACTOR = True
        print("QtInteractor initialized with Windows OpenGL compatibility")
    except ImportError:
        HAS_QTINTERACTOR = False
    except Exception as e:
        print(f"QtInteractor initialization warning: {e}")
        HAS_QTINTERACTOR = False
else:
    HAS_QTINTERACTOR = False

# Import core modules with fallbacks
try:
    from ..config.config import SlicerConfig
    from ..core.slicer_core import SlicerCore
    from ..core.gcode_writer import GCodeWriter
    from ..core.mesh_handler import MeshHandler
    from ..kinematics.five_axis_kinematics import FiveAxisKinematics, MachineConfig, AxisLimits
    from ..engines.five_axis_slicer_engine import FiveAxisSlicingEngine, SliceParameters
except ImportError:
    # Fallback imports
    try:
        from config.config import SlicerConfig
        from core.slicer_core import SlicerCore
        from core.gcode_writer import GCodeWriter
        from core.mesh_handler import MeshHandler
        from kinematics.five_axis_kinematics import FiveAxisKinematics, MachineConfig, AxisLimits
        from engines.five_axis_slicer_engine import FiveAxisSlicingEngine, SliceParameters
    except ImportError:
        # Set None for missing components
        SlicerConfig = None
        SlicerCore = None
        GCodeWriter = None
        MeshHandler = None
        FiveAxisKinematics = None
        MachineConfig = None
        AxisLimits = None
        FiveAxisSlicingEngine = None
        SliceParameters = None


class Clean5AxisSlicerGUI(QMainWindow):
    """Clean, professional 5-axis slicer GUI focused on essential functionality."""

    def __init__(self):
        super().__init__()
        self.mesh = None
        self.original_mesh = None
        self.current_layers = []
        self.settings = QSettings('5AxisSlicer', 'CleanGUI')

        # Initialize core components
        self.init_core_components()

        # Setup UI
        self.init_ui()
        self.load_settings()

        # Set default mode
        self.current_mode = "3axis"

        # Initialize new machine configuration
        self.build_plate_type = 'square'  # Default to square build plate
        self.build_plate_x = 220  # Default X dimension
        self.build_plate_y = 210  # Default Y dimension
        self.build_plate_diameter = 200  # Default round diameter
        self.a_axis_angle = 0  # A-axis rotation angle
        self.b_axis_angle = 0  # B-axis rotation angle

    def init_core_components(self):
        """Initialize core slicing components."""
        try:
            self.config = SlicerConfig() if SlicerConfig else None
            self.slicer_core = SlicerCore(self.config) if SlicerCore and self.config else None
            self.gcode_writer = GCodeWriter(self.config) if GCodeWriter and self.config else None
        except Exception as e:
            print(f"Warning: Core components initialization failed: {e}")
            self.config = None
            self.slicer_core = None
            self.gcode_writer = None

    def init_ui(self):
        """Initialize the user interface."""
        self.setWindowTitle("Advanced 5-Axis Slicer - Professional")
        self.setGeometry(100, 100, 1400, 900)
        self.setMinimumSize(1300, 850)

        # Apply professional styling
        self.apply_professional_style()

        # Create main layout
        main_splitter = QSplitter(Qt.Orientation.Horizontal)
        self.setCentralWidget(main_splitter)

        # Left control panel (350px)
        left_panel = self.create_control_panel()
        main_splitter.addWidget(left_panel)

        # Right 3D viewer panel
        right_panel = self.create_viewer_panel()
        main_splitter.addWidget(right_panel)

        # Set optimal splitter ratio (left panel gets more space)
        main_splitter.setSizes([420, 980])

        # Create status bar
        self.create_status_bar()

        # Create menu bar
        self.create_menu_bar()

        self.show()

    def apply_professional_style(self):
        """Apply clean professional styling with high contrast."""
        self.setStyleSheet("""
            QMainWindow {
                background-color: #f5f5f5;
                color: #000000;
            }
            QWidget {
                background-color: #f5f5f5;
                color: #000000;
            }
            QGroupBox {
                font-weight: bold;
                font-size: 11px;
                border: 2px solid #888888;
                border-radius: 6px;
                margin-top: 12px;
                padding-top: 8px;
                background-color: #ffffff;
                color: #000000;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 6px 0 6px;
                background-color: #ffffff;
                color: #000000;
            }
            QPushButton {
                background-color: #0078d4;
                border: 2px solid #005a9e;
                color: #ffffff;
                padding: 10px 14px;
                border-radius: 5px;
                font-weight: bold;
                font-size: 11px;
                min-height: 22px;
            }
            QPushButton:hover {
                background-color: #106ebe;
                border-color: #004578;
            }
            QPushButton:pressed {
                background-color: #005a9e;
                border-color: #003d6b;
            }
            QPushButton:disabled {
                background-color: #d0d0d0;
                color: #808080;
                border-color: #a0a0a0;
            }
            QSpinBox, QDoubleSpinBox, QComboBox {
                background-color: #ffffff;
                border: 1px solid #cccccc;
                padding: 6px;
                border-radius: 3px;
                min-height: 22px;
                font-size: 11px;
                color: #000000;
            }
            QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {
                border-color: #0078d4;
                border-width: 2px;
            }
            QRadioButton {
                font-size: 11px;
                font-weight: bold;
                color: #000000;
                spacing: 6px;
            }
            QRadioButton::indicator {
                width: 16px;
                height: 16px;
            }
            QCheckBox {
                font-size: 11px;
                font-weight: bold;
                color: #000000;
                spacing: 6px;
            }
            QCheckBox::indicator {
                width: 16px;
                height: 16px;
            }
            QLabel {
                font-size: 11px;
                color: #000000;
                font-weight: normal;
            }
            QScrollArea {
                background-color: #f5f5f5;
                border: none;
            }
            QScrollBar:vertical {
                background-color: #e0e0e0;
                width: 12px;
                border-radius: 6px;
            }
            QScrollBar::handle:vertical {
                background-color: #888888;
                border-radius: 6px;
                min-height: 20px;
            }
            QScrollBar::handle:vertical:hover {
                background-color: #666666;
            }
            QStatusBar {
                background-color: #e0e0e0;
                color: #000000;
                border-top: 1px solid #888888;
                font-size: 11px;
            }
            QSlider::groove:horizontal {
                border: 1px solid #cccccc;
                height: 6px;
                background-color: #f0f0f0;
                border-radius: 3px;
            }
            QSlider::handle:horizontal {
                background-color: #0078d4;
                border: 1px solid #005a9e;
                width: 16px;
                margin: -5px 0;
                border-radius: 8px;
            }
            QSlider::handle:horizontal:hover {
                background-color: #106ebe;
            }
        """)

    def create_control_panel(self):
        """Create the left control panel with essential 5-axis controls."""
        panel = QWidget()
        panel.setMinimumWidth(400)
        panel.setMaximumWidth(420)

        # Main panel layout
        panel_layout = QVBoxLayout()
        panel_layout.setContentsMargins(5, 5, 5, 5)

        # Create scrollable area for all controls
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll.setFrameShape(QFrame.Shape.NoFrame)  # Remove scroll area border

        # Content widget with proper sizing
        content = QWidget()
        layout = QVBoxLayout()
        layout.setSpacing(8)  # Reduce spacing between groups
        layout.setContentsMargins(8, 8, 8, 8)

        # 1. MODEL SECTION
        model_group = QGroupBox("Model")
        model_layout = QVBoxLayout()

        # Load model button
        self.load_button = QPushButton("LOAD 3D MODEL")
        self.load_button.setMinimumHeight(50)
        font = QFont()
        font.setPointSize(14)
        font.setBold(True)
        self.load_button.setFont(font)
        self.load_button.setStyleSheet("""
            QPushButton {
                background-color: #0078d4;
                border: 2px solid #005a9e;
                color: #ffffff;
                font-size: 13px;
                font-weight: bold;
                border-radius: 6px;
                padding: 10px;
            }
            QPushButton:hover {
                background-color: #106ebe;
                border-color: #004578;
            }
        """)
        self.load_button.clicked.connect(self.load_model)
        model_layout.addWidget(self.load_button)

        # Model info
        self.model_info = QLabel("No model loaded")
        self.model_info.setStyleSheet("""
            color: #333333;
            font-size: 10px;
            font-weight: bold;
            padding: 4px;
            background-color: #f8f8f8;
            border: 1px solid #ddd;
            border-radius: 4px;
            max-height: 40px;
        """)
        self.model_info.setWordWrap(True)
        model_layout.addWidget(self.model_info)

        model_group.setLayout(model_layout)
        layout.addWidget(model_group)

        # 2. SLICING MODE SECTION
        mode_group = QGroupBox("Slicing Mode")
        mode_layout = QVBoxLayout()

        self.mode_group = QButtonGroup()

        self.mode_3axis = QRadioButton("3-Axis (Traditional)")
        self.mode_3axis.setChecked(True)
        self.mode_group.addButton(self.mode_3axis, 0)
        mode_layout.addWidget(self.mode_3axis)

        self.mode_3plus2 = QRadioButton("3+2 Indexed")
        self.mode_group.addButton(self.mode_3plus2, 1)
        mode_layout.addWidget(self.mode_3plus2)

        self.mode_5axis = QRadioButton("5-Axis Continuous")
        self.mode_group.addButton(self.mode_5axis, 2)
        mode_layout.addWidget(self.mode_5axis)

        # Connect mode change signals
        self.mode_3axis.toggled.connect(self.on_mode_changed)
        self.mode_3plus2.toggled.connect(self.on_mode_changed)
        self.mode_5axis.toggled.connect(self.on_mode_changed)

        mode_group.setLayout(mode_layout)
        layout.addWidget(mode_group)

        # 3. PRINT SETTINGS SECTION
        print_group = QGroupBox("Print Settings")
        print_layout = QFormLayout()
        print_layout.setSpacing(4)  # Reduce spacing in form

        # Layer height
        self.layer_height = QDoubleSpinBox()
        self.layer_height.setRange(0.05, 1.0)
        self.layer_height.setValue(0.2)
        self.layer_height.setSingleStep(0.05)
        self.layer_height.setSuffix(" mm")
        print_layout.addRow("Layer Height:", self.layer_height)

        # Line width
        self.line_width = QDoubleSpinBox()
        self.line_width.setRange(0.1, 2.0)
        self.line_width.setValue(0.4)
        self.line_width.setSingleStep(0.1)
        self.line_width.setSuffix(" mm")
        print_layout.addRow("Line Width:", self.line_width)

        # Print speed
        self.print_speed = QSpinBox()
        self.print_speed.setRange(10, 300)
        self.print_speed.setValue(60)
        self.print_speed.setSuffix(" mm/s")
        print_layout.addRow("Print Speed:", self.print_speed)

        # Infill density
        self.infill_density = QSpinBox()
        self.infill_density.setRange(0, 100)
        self.infill_density.setValue(20)
        self.infill_density.setSuffix(" %")
        print_layout.addRow("Infill Density:", self.infill_density)

        print_group.setLayout(print_layout)
        layout.addWidget(print_group)

        # 4. 5-AXIS SETTINGS SECTION
        axis5_group = QGroupBox("5-Axis Settings")
        axis5_layout = QFormLayout()
        axis5_layout.setSpacing(4)  # Reduce spacing in form

        # Non-planar mode
        self.nonplanar_mode = QComboBox()
        self.nonplanar_mode.addItems([
            "Planar Only",
            "3-Axis Non-planar",
            "5-Axis Non-planar"
        ])
        axis5_layout.addRow("Non-planar Mode:", self.nonplanar_mode)

        # Collision avoidance
        self.collision_avoidance = QCheckBox("Enable Collision Avoidance")
        self.collision_avoidance.setChecked(True)
        axis5_layout.addRow(self.collision_avoidance)

        # Adaptive layers
        self.adaptive_layers = QCheckBox("Adaptive Layer Heights")
        self.adaptive_layers.setChecked(False)
        axis5_layout.addRow(self.adaptive_layers)

        axis5_group.setLayout(axis5_layout)
        layout.addWidget(axis5_group)

        # 5. MACHINE CONFIGURATION SECTION
        machine_group = QGroupBox("Machine Configuration")
        machine_layout = QFormLayout()
        machine_layout.setSpacing(4)  # Reduce spacing in form

        # Machine type
        self.machine_type = QComboBox()
        self.machine_type.addItems([
            "Trunnion Table",
            "Nutating Head",
            "Fork Head"
        ])
        machine_layout.addRow("Machine Type:", self.machine_type)

        # Build plate configuration
        plate_group = QGroupBox("Build Plate Configuration")
        plate_group_layout = QFormLayout()

        # Build plate type
        self.build_plate_type_combo = QComboBox()
        self.build_plate_type_combo.addItems(["Square", "Round"])
        self.build_plate_type_combo.currentTextChanged.connect(self.update_build_plate_type)
        plate_group_layout.addRow("Type:", self.build_plate_type_combo)

        # Square dimensions (X and Y)
        square_layout = QHBoxLayout()
        square_layout.addWidget(QLabel("X:"))
        self.build_plate_x_spin = QSpinBox()
        self.build_plate_x_spin.setRange(100, 500)
        self.build_plate_x_spin.setValue(220)
        self.build_plate_x_spin.setSuffix(" mm")
        self.build_plate_x_spin.valueChanged.connect(self.update_build_plate_dimensions)
        square_layout.addWidget(self.build_plate_x_spin)

        square_layout.addWidget(QLabel("Y:"))
        self.build_plate_y_spin = QSpinBox()
        self.build_plate_y_spin.setRange(100, 500)
        self.build_plate_y_spin.setValue(210)
        self.build_plate_y_spin.setSuffix(" mm")
        self.build_plate_y_spin.valueChanged.connect(self.update_build_plate_dimensions)
        square_layout.addWidget(self.build_plate_y_spin)

        plate_group_layout.addRow("Square Size:", square_layout)

        # Round diameter
        self.build_plate_diameter_spin = QSpinBox()
        self.build_plate_diameter_spin.setRange(100, 500)
        self.build_plate_diameter_spin.setValue(200)
        self.build_plate_diameter_spin.setSuffix(" mm")
        self.build_plate_diameter_spin.valueChanged.connect(self.update_build_plate_dimensions)
        plate_group_layout.addRow("Round Diameter:", self.build_plate_diameter_spin)

        plate_group.setLayout(plate_group_layout)
        machine_layout.addRow(plate_group)

        # A and B axis rotation controls
        rotation_group = QGroupBox("Axis Rotation")
        rotation_layout = QFormLayout()

        # A-axis limits configuration
        a_limits_layout = QHBoxLayout()
        a_limits_layout.addWidget(QLabel("Min:"))
        self.a_min_spin = QSpinBox()
        self.a_min_spin.setRange(-180, 180)
        self.a_min_spin.setValue(-180)
        self.a_min_spin.setSuffix("°")
        self.a_min_spin.valueChanged.connect(self.update_a_limits)
        a_limits_layout.addWidget(self.a_min_spin)

        a_limits_layout.addWidget(QLabel("Max:"))
        self.a_max_spin = QSpinBox()
        self.a_max_spin.setRange(-180, 180)
        self.a_max_spin.setValue(180)
        self.a_max_spin.setSuffix("°")
        self.a_max_spin.valueChanged.connect(self.update_a_limits)
        a_limits_layout.addWidget(self.a_max_spin)

        rotation_layout.addRow("A-Axis Limits:", a_limits_layout)

        # A-axis rotation (typically table rotation)
        a_layout = QHBoxLayout()
        self.a_axis_spin = QSpinBox()
        self.a_axis_spin.setRange(-180, 180)
        self.a_axis_spin.setValue(0)
        self.a_axis_spin.setSuffix("°")
        self.a_axis_spin.valueChanged.connect(self.update_a_axis_rotation)
        a_layout.addWidget(self.a_axis_spin)

        # A-axis slider for easier control
        self.a_axis_slider = QSlider(Qt.Orientation.Horizontal)
        self.a_axis_slider.setRange(-180, 180)
        self.a_axis_slider.setValue(0)
        self.a_axis_slider.valueChanged.connect(self.a_axis_spin.setValue)
        self.a_axis_spin.valueChanged.connect(self.a_axis_slider.setValue)
        a_layout.addWidget(self.a_axis_slider)

        rotation_layout.addRow("A-Axis:", a_layout)

        # B-axis limits configuration
        b_limits_layout = QHBoxLayout()
        b_limits_layout.addWidget(QLabel("Min:"))
        self.b_min_spin = QSpinBox()
        self.b_min_spin.setRange(-90, 90)
        self.b_min_spin.setValue(-90)
        self.b_min_spin.setSuffix("°")
        self.b_min_spin.valueChanged.connect(self.update_b_limits)
        b_limits_layout.addWidget(self.b_min_spin)

        b_limits_layout.addWidget(QLabel("Max:"))
        self.b_max_spin = QSpinBox()
        self.b_max_spin.setRange(-90, 90)
        self.b_max_spin.setValue(90)
        self.b_max_spin.setSuffix("°")
        self.b_max_spin.valueChanged.connect(self.update_b_limits)
        b_limits_layout.addWidget(self.b_max_spin)

        rotation_layout.addRow("B-Axis Limits:", b_limits_layout)

        # B-axis rotation (typically tilt/swivel)
        b_layout = QHBoxLayout()
        self.b_axis_spin = QSpinBox()
        self.b_axis_spin.setRange(-90, 90)
        self.b_axis_spin.setValue(0)
        self.b_axis_spin.setSuffix("°")
        self.b_axis_spin.valueChanged.connect(self.update_b_axis_rotation)
        b_layout.addWidget(self.b_axis_spin)

        # B-axis slider
        self.b_axis_slider = QSlider(Qt.Orientation.Horizontal)
        self.b_axis_slider.setRange(-90, 90)
        self.b_axis_slider.setValue(0)
        self.b_axis_slider.valueChanged.connect(self.b_axis_spin.setValue)
        self.b_axis_spin.valueChanged.connect(self.b_axis_slider.setValue)
        b_layout.addWidget(self.b_axis_slider)

        rotation_layout.addRow("B-Axis:", b_layout)

        rotation_group.setLayout(rotation_layout)
        machine_layout.addRow(rotation_group)

        # Build volume (legacy - keeping for compatibility)
        build_layout = QHBoxLayout()
        self.build_x = QSpinBox()
        self.build_x.setRange(50, 500)
        self.build_x.setValue(250)
        self.build_x.setSuffix(" mm")
        build_layout.addWidget(self.build_x)

        self.build_y = QSpinBox()
        self.build_y.setRange(50, 500)
        self.build_y.setValue(210)
        self.build_y.setSuffix(" mm")
        build_layout.addWidget(self.build_y)

        self.build_z = QSpinBox()
        self.build_z.setRange(50, 500)
        self.build_z.setValue(210)
        self.build_z.setSuffix(" mm")
        build_layout.addWidget(self.build_z)

        machine_layout.addRow("Build Volume:", build_layout)

        machine_group.setLayout(machine_layout)
        layout.addWidget(machine_group)

        # 6. SLICE BUTTON
        self.slice_button = QPushButton("START SLICING")
        self.slice_button.setMinimumHeight(60)
        slice_font = QFont()
        slice_font.setPointSize(16)
        slice_font.setBold(True)
        self.slice_button.setFont(slice_font)
        self.slice_button.setStyleSheet("""
            QPushButton {
                background-color: #28a745;
                border: 2px solid #1e7e34;
                color: #ffffff;
                font-size: 14px;
                font-weight: bold;
                border-radius: 6px;
                padding: 12px;
            }
            QPushButton:hover {
                background-color: #34ce57;
                border-color: #28a745;
            }
            QPushButton:pressed {
                background-color: #1e7e34;
                border-color: #155724;
            }
            QPushButton:disabled {
                background-color: #d0d0d0;
                color: #808080;
                border-color: #a0a0a0;
            }
        """)
        self.slice_button.clicked.connect(self.start_slicing)
        layout.addWidget(self.slice_button)

        # Progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        self.progress_bar.setMaximumHeight(25)
        layout.addWidget(self.progress_bar)

        # Add stretch to push everything to top
        layout.addStretch()

        # Set layout and ensure proper sizing
        content.setLayout(layout)
        content.setMinimumHeight(800)  # Ensure content is tall enough
        scroll.setWidget(content)

        panel_layout.addWidget(scroll)
        panel.setLayout(panel_layout)

        return panel

    def create_viewer_panel(self):
        """Create the right panel with tabbed 3D viewer (Prepare/Preview tabs like Orca Slicer)."""
        panel = QWidget()
        layout = QVBoxLayout()

        # Create tabbed viewer like Orca Slicer with better styling
        self.viewer_tabs = QTabWidget()
        self.viewer_tabs.setStyleSheet("""
            QTabWidget::pane {
                border: 2px solid #888888;
                border-radius: 6px;
                background-color: #ffffff;
            }
            QTabWidget::tab-bar {
                alignment: left;
            }
            QTabBar::tab {
                background-color: #e0e0e0;
                color: #333333;
                padding: 12px 20px;
                margin-right: 2px;
                border: 2px solid #888888;
                border-bottom: none;
                border-top-left-radius: 6px;
                border-top-right-radius: 6px;
                font-weight: bold;
                font-size: 13px;
                min-width: 100px;
            }
            QTabBar::tab:selected {
                background-color: #0078d4;
                color: #ffffff;
                border-color: #005a9e;
            }
            QTabBar::tab:hover:!selected {
                background-color: #f0f0f0;
                color: #0078d4;
            }
            QTabBar::tab:pressed {
                background-color: #005a9e;
                color: #ffffff;
            }
        """)

        # Prepare tab (Model view)
        self.prepare_tab = self.create_prepare_tab()
        self.viewer_tabs.addTab(self.prepare_tab, "Prepare")

        # Preview tab (Slicer/G-code view)
        self.preview_tab = self.create_preview_tab()
        self.viewer_tabs.addTab(self.preview_tab, "Preview")

        # Connect tab change signal for additional visual feedback
        self.viewer_tabs.currentChanged.connect(self.on_tab_changed)

        layout.addWidget(self.viewer_tabs)

        # Log panel with better styling
        log_group = QGroupBox("Process Log")
        log_group.setMaximumHeight(120)
        log_layout = QVBoxLayout()
        log_layout.setContentsMargins(5, 5, 5, 5)

        self.log_text = QTextEdit()
        self.log_text.setMaximumHeight(90)
        self.log_text.setReadOnly(True)
        self.log_text.setStyleSheet("""
            QTextEdit {
                background-color: #f8f8f8;
                border: 1px solid #cccccc;
                border-radius: 4px;
                font-family: 'Consolas', 'Monaco', monospace;
                font-size: 10px;
                color: #333333;
                padding: 4px;
            }
        """)
        log_layout.addWidget(self.log_text)

        log_group.setLayout(log_layout)
        layout.addWidget(log_group)

        # Set proportions: 85% viewer tabs, 15% log
        layout.setStretchFactor(self.viewer_tabs, 5)
        layout.setStretchFactor(log_group, 1)

        panel.setLayout(layout)
        return panel

    def create_prepare_tab(self):
        """Create the Prepare tab for model viewing (like Orca Slicer's Prepare tab)."""
        tab = QWidget()
        layout = QVBoxLayout()

        # 3D Model Viewer
        viewer_group = QGroupBox("3D Model Viewer")
        viewer_layout = QVBoxLayout()

        if HAS_QTINTERACTOR:
            try:
                # Create PyVista QtInteractor for model viewing
                self.model_plotter = QtInteractor(tab)

                # Configure for model viewing (like Orca's GLCanvas3D)
                self.model_plotter.set_background('white')

                # Configure rendering for model display
                try:
                    self.model_plotter.enable_trackball_style()
                    self.model_plotter.disable_anti_aliasing()

                    # Add build plate like Orca's Bed3D
                    self.add_build_plate(self.model_plotter)

                    print("Prepare tab 3D viewer initialized successfully")
                except Exception as render_e:
                    print(f"Warning: Some 3D features limited in Prepare tab ({render_e})")

                viewer_layout.addWidget(self.model_plotter)

            except Exception as e:
                print(f"Prepare tab 3D viewer failed: {e}")
                self.model_plotter = QLabel("3D Model Viewer Unavailable")
                self.model_plotter.setAlignment(Qt.AlignmentFlag.AlignCenter)
                self.model_plotter.setStyleSheet("""
                    QLabel {
                        background-color: #f0f0f0;
                        border: 2px dashed #cccccc;
                        font-size: 14px;
                        color: #666666;
                        padding: 20px;
                    }
                """)
                viewer_layout.addWidget(self.model_plotter)
        else:
            # Use matplotlib 3D viewer as fallback
            print("Using matplotlib 3D viewer as fallback")
            from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
            from matplotlib.figure import Figure
            from mpl_toolkits.mplot3d import Axes3D

            self.model_figure = Figure(figsize=(8, 6))
            self.model_canvas = FigureCanvas(self.model_figure)
            self.model_ax = self.model_figure.add_subplot(111, projection='3d')

            # Configure 3D axes like a proper model viewer
            self.model_ax.set_xlabel('X (mm)')
            self.model_ax.set_ylabel('Y (mm)')
            self.model_ax.set_zlabel('Z (mm)')
            self.model_ax.set_facecolor('white')
            self.model_figure.patch.set_facecolor('white')

            # Store references for model display
            self.model_plotter = self.model_canvas
            self.use_matplotlib_viewer = True

            viewer_layout.addWidget(self.model_canvas)

        viewer_group.setLayout(viewer_layout)
        layout.addWidget(viewer_group)

        tab.setLayout(layout)
        return tab

    def create_preview_tab(self):
        """Create the Preview tab for G-code/layer viewing (like Orca Slicer's Preview tab)."""
        tab = QWidget()
        main_layout = QHBoxLayout()  # Main horizontal layout
        main_layout.setSpacing(5)

        # Left sidebar with vertical layer slider and controls
        left_sidebar = self.create_preview_sidebar()
        main_layout.addWidget(left_sidebar)

        # Right side layout for viewer and top controls
        right_layout = QVBoxLayout()

        # Top controls (compact horizontal bar)
        top_controls = self.create_preview_top_controls()
        right_layout.addWidget(top_controls)

        # G-code/Layer Viewer
        viewer_group = QGroupBox("G-code Preview")
        viewer_layout = QVBoxLayout()
        viewer_layout.setContentsMargins(5, 5, 5, 5)

        # Always use matplotlib-based 2D preview for reliability
        try:
            from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
            from matplotlib.figure import Figure
            import matplotlib.pyplot as plt

            # Create matplotlib figure for layer preview (supports both 2D and 3D)
            self.preview_figure = Figure(figsize=(8, 6), facecolor='white')
            self.gcode_plotter = FigureCanvas(self.preview_figure)

            # Initialize with 2D view
            self.setup_2d_view()

            self.preview_figure.tight_layout()
            viewer_layout.addWidget(self.gcode_plotter)

            print("2D layer preview initialized successfully using matplotlib")

        except ImportError:
            # Fallback to simple label if matplotlib is not available
            self.gcode_plotter = QLabel("Layer Preview Unavailable\n\nMatplotlib not installed\n\npip install matplotlib")
            self.gcode_plotter.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.gcode_plotter.setStyleSheet("""
                QLabel {
                    background-color: #f0f0f0;
                    border: 2px dashed #cccccc;
                    font-size: 14px;
                    color: #666666;
                    padding: 20px;
                }
            """)
            viewer_layout.addWidget(self.gcode_plotter)

        viewer_group.setLayout(viewer_layout)
        right_layout.addWidget(viewer_group)

        # Initialize animation timer
        self.animation_timer = QTimer()
        self.animation_timer.timeout.connect(self.animate_layer)
        self.is_animating = False

        main_layout.addLayout(right_layout)
        tab.setLayout(main_layout)
        return tab

    def create_preview_sidebar(self):
        """Create the left sidebar with vertical layer slider and controls."""
        sidebar = QWidget()
        sidebar.setFixedWidth(120)
        sidebar.setStyleSheet("""
            QWidget {
                background-color: #f8f8f8;
                border-right: 1px solid #cccccc;
            }
        """)
        layout = QVBoxLayout()
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)

        # Layer info at top
        info_group = QGroupBox("Layer")
        info_layout = QVBoxLayout()
        info_layout.setSpacing(4)

        self.layer_label = QLabel("0 / 0")
        self.layer_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.layer_label.setStyleSheet("""
            QLabel {
                font-weight: bold;
                font-size: 12px;
                padding: 4px;
                background-color: #ffffff;
                border: 1px solid #cccccc;
                border-radius: 3px;
            }
        """)
        info_layout.addWidget(self.layer_label)

        info_group.setLayout(info_layout)
        layout.addWidget(info_group)

        # Vertical layer slider (main feature)
        slider_group = QGroupBox("Scrub")
        slider_layout = QVBoxLayout()
        slider_layout.setContentsMargins(4, 4, 4, 4)

        self.layer_slider = QSlider(Qt.Orientation.Vertical)
        self.layer_slider.setRange(0, 100)
        self.layer_slider.setValue(0)
        self.layer_slider.valueChanged.connect(self.on_layer_changed)
        self.layer_slider.setStyleSheet("""
            QSlider::groove:vertical {
                background-color: #e0e0e0;
                width: 8px;
                border-radius: 4px;
            }
            QSlider::handle:vertical {
                background-color: #0078d4;
                border: 2px solid #005a9e;
                height: 20px;
                margin: 0 -6px;
                border-radius: 10px;
            }
            QSlider::handle:vertical:hover {
                background-color: #106ebe;
            }
        """)
        slider_layout.addWidget(self.layer_slider)

        slider_group.setLayout(slider_layout)
        layout.addWidget(slider_group)

        # View options
        view_group = QGroupBox("View")
        view_layout = QVBoxLayout()
        view_layout.setSpacing(6)

        # 2D/3D toggle
        self.view_2d = QRadioButton("2D Top")
        self.view_3d = QRadioButton("3D Space")
        self.view_2d.setChecked(True)  # Default to 2D

        self.view_2d.toggled.connect(self.on_view_mode_changed)
        self.view_3d.toggled.connect(self.on_view_mode_changed)

        view_style = """
            QRadioButton {
                font-size: 10px;
                font-weight: bold;
            }
        """
        self.view_2d.setStyleSheet(view_style)
        self.view_3d.setStyleSheet(view_style)

        view_layout.addWidget(self.view_2d)
        view_layout.addWidget(self.view_3d)
        view_group.setLayout(view_layout)
        layout.addWidget(view_group)

        # Layer options
        options_group = QGroupBox("Options")
        options_layout = QVBoxLayout()
        options_layout.setSpacing(6)

        self.show_cumulative = QCheckBox("Previous\nLayers")
        self.show_cumulative.setChecked(True)
        self.show_cumulative.toggled.connect(self.update_preview_display)
        self.show_cumulative.setStyleSheet("""
            QCheckBox {
                font-size: 10px;
                font-weight: bold;
            }
        """)
        options_layout.addWidget(self.show_cumulative)

        # Range controls
        range_layout = QVBoxLayout()
        range_layout.setSpacing(2)
        range_label = QLabel("Range:")
        range_label.setStyleSheet("font-size: 10px; font-weight: bold;")
        range_layout.addWidget(range_label)

        # Layer range spinner with higher limits
        self.layer_range_spin = QSpinBox()
        self.layer_range_spin.setRange(1, 50)  # Much higher range for detailed inspection
        self.layer_range_spin.setValue(5)      # Better default
        self.layer_range_spin.setSuffix(" lay")
        self.layer_range_spin.setMaximumHeight(25)
        self.layer_range_spin.valueChanged.connect(self.update_preview_display)
        range_layout.addWidget(self.layer_range_spin)

        # "Show all previous" option
        self.show_all_previous = QCheckBox("All Previous")
        self.show_all_previous.setChecked(False)
        self.show_all_previous.toggled.connect(self.update_preview_display)
        self.show_all_previous.setStyleSheet("""
            QCheckBox {
                font-size: 9px;
                font-weight: bold;
            }
        """)
        self.show_all_previous.setToolTip("Show all layers from bottom to current (progressive build)")
        range_layout.addWidget(self.show_all_previous)

        options_layout.addLayout(range_layout)

        options_group.setLayout(options_layout)
        layout.addWidget(options_group)

        # Path type filters
        filters_group = QGroupBox("Show")
        filters_layout = QVBoxLayout()
        filters_layout.setSpacing(4)

        self.show_perimeters = QCheckBox("Perimeters")
        self.show_perimeters.setChecked(True)
        self.show_infill = QCheckBox("Infill")
        self.show_infill.setChecked(True)  # Show infill by default
        self.show_travels = QCheckBox("Travels")
        self.show_supports = QCheckBox("Supports")

        filter_style = """
            QCheckBox {
                font-size: 10px;
                font-weight: bold;
                spacing: 2px;
            }
            QCheckBox::indicator {
                width: 14px;
                height: 14px;
            }
        """

        for checkbox in [self.show_perimeters, self.show_infill, self.show_travels, self.show_supports]:
            checkbox.setStyleSheet(filter_style)
            checkbox.toggled.connect(self.update_preview_display)
            filters_layout.addWidget(checkbox)

        filters_group.setLayout(filters_layout)
        layout.addWidget(filters_group)

        # Add stretch to push everything to top
        layout.addStretch()

        sidebar.setLayout(layout)
        return sidebar

    def create_preview_top_controls(self):
        """Create the top control bar for animation controls."""
        controls_group = QGroupBox("Animation")
        controls_group.setMaximumHeight(70)
        controls_layout = QHBoxLayout()
        controls_layout.setSpacing(8)

        # Play/pause button
        self.play_button = QPushButton("▶")
        self.play_button.setMaximumWidth(40)
        self.play_button.setMaximumHeight(35)
        self.play_button.setStyleSheet("""
            QPushButton {
                background-color: #28a745;
                border: 2px solid #1e7e34;
                color: white;
                font-weight: bold;
                font-size: 14px;
                border-radius: 4px;
            }
            QPushButton:hover {
                background-color: #34ce57;
            }
            QPushButton:pressed {
                background-color: #1e7e34;
            }
        """)
        self.play_button.clicked.connect(self.toggle_animation)
        controls_layout.addWidget(self.play_button)

        # Slicing animation checkbox
        self.enable_slicing_animation = QCheckBox("Live Slicing")
        self.enable_slicing_animation.setChecked(True)
        self.enable_slicing_animation.setToolTip("Show layers being built during slicing process")
        self.enable_slicing_animation.setMaximumWidth(90)
        controls_layout.addWidget(self.enable_slicing_animation)

        # Speed control
        speed_label = QLabel("Speed:")
        speed_label.setMaximumWidth(45)
        controls_layout.addWidget(speed_label)

        self.speed_slider = QSlider(Qt.Orientation.Horizontal)
        self.speed_slider.setRange(1, 10)
        self.speed_slider.setValue(5)
        self.speed_slider.setMaximumWidth(100)
        controls_layout.addWidget(self.speed_slider)

        # Add stretch to center the controls
        controls_layout.addStretch()

        controls_group.setLayout(controls_layout)
        return controls_group

    def add_build_plate(self, plotter):
        """Add build plate to plotter with accurate X/Y dimensions."""
        try:
            # Check if plotter is valid PyVista plotter
            if isinstance(plotter, QLabel) or not hasattr(plotter, 'add_mesh'):
                return  # Skip for fallback label

            import pyvista as pv

            # Get configured build plate settings
            plate_type = getattr(self, 'build_plate_type', 'square')
            plate_x = getattr(self, 'build_plate_x', 220)
            plate_y = getattr(self, 'build_plate_y', 210)
            plate_diameter = getattr(self, 'build_plate_diameter', 200)

            if plate_type == 'round':
                # Create circular build plate
                circle = pv.Circle(radius=plate_diameter/2, resolution=50)
                # Extrude slightly for visibility
                bed = circle.extrude([0, 0, 1], height=0.5)
                size_text = f"Round Build Plate: {plate_diameter}mm"
            else:
                # Create rectangular build plate using X/Y dimensions
                bed = pv.Cube(center=(0, 0, 0.25),
                             x_length=plate_x, y_length=plate_y, z_length=0.5)
                size_text = f"Square Build Plate: {plate_x}×{plate_y}mm"

            # Add build plate with professional appearance
            plotter.add_mesh(bed, color='lightgray', opacity=0.4, show_edges=True)

            # Add coordinate axes for reference
            plotter.show_axes()

            # Add build plate boundary line for better visibility
            if plate_type == 'round':
                # Circular boundary at Z=0
                boundary = pv.Circle(radius=plate_diameter/2, resolution=100)
                boundary.translate([0, 0, 0.01])  # Slightly above Z=0
                plotter.add_mesh(boundary, color='darkgray', line_width=2, style='wireframe')
            else:
                # Rectangular boundary at Z=0
                corners = [
                    [-plate_x/2, -plate_y/2, 0.01],
                    [plate_x/2, -plate_y/2, 0.01],
                    [plate_x/2, plate_y/2, 0.01],
                    [-plate_x/2, plate_y/2, 0.01],
                    [-plate_x/2, -plate_y/2, 0.01]  # Close the loop
                ]
                boundary = pv.Spline(corners)
                plotter.add_mesh(boundary, color='darkgray', line_width=2)

            # Add size label
            plotter.add_text(size_text, position='lower_right', font_size=10, color='black')

        except Exception as e:
            print(f"Warning: Could not add build plate: {e}")

    def on_tab_changed(self, index):
        """Handle tab selection changes with visual feedback."""
        tab_names = ["Prepare", "Preview"]
        if index < len(tab_names):
            self.log_message(f"Switched to {tab_names[index]} tab")

    def on_layer_changed(self, value):
        """Handle layer slider changes (like Orca's layer scrubbing)."""
        if hasattr(self, 'current_layers') and self.current_layers:
            max_layer = len(self.current_layers) - 1
            layer_num = min(value, max_layer)

            # Check if this is 5-axis non-planar mode for progress-based viewing
            is_5axis_nonplanar = (hasattr(self, 'current_mode') and
                                self.current_mode in ['5-axis', 'non-planar'])

            if layer_num < len(self.current_layers):
                layer_data = self.current_layers[layer_num]

                if is_5axis_nonplanar:
                    # For 5-axis/non-planar: show progress % instead of z-height
                    progress_percent = (layer_num / max_layer * 100) if max_layer > 0 else 0

                    # Try to get position info if available
                    position_info = ""
                    if 'position' in layer_data and isinstance(layer_data['position'], (list, tuple)) and len(layer_data['position']) >= 3:
                        x, y, z = layer_data['position'][:3]
                        position_info = f" | Pos: ({x:.1f}, {y:.1f}, {z:.1f})"
                    elif 'chunk_index' in layer_data:
                        chunk_idx = layer_data['chunk_index']
                        layer_in_chunk = layer_data.get('layer_in_chunk', 0)
                        position_info = f" | Chunk {chunk_idx}, Layer {layer_in_chunk}"

                    layer_info = f"{layer_num} / {max_layer} | Progress: {progress_percent:.1f}%{position_info}"
                else:
                    # For 3-axis: use traditional z-height display
                    if 'z_height' in layer_data:
                        z_height = layer_data['z_height']
                    elif 'position' in layer_data and isinstance(layer_data['position'], (list, tuple)) and len(layer_data['position']) >= 3:
                        z_height = layer_data['position'][2]  # Z coordinate from 5-axis position
                    else:
                        z_height = layer_num * self.layer_height.value()

                    thickness = self.layer_height.value()
                    layer_info = f"{layer_num} / {max_layer} | Z: {z_height:.2f}mm | T: {thickness:.2f}mm"
            else:
                if is_5axis_nonplanar:
                    layer_info = f"{value} / 0 | Progress: 0.0%"
                else:
                    layer_info = f"{value} / 0 | Z: 0.00mm | T: 0.00mm"

            self.layer_label.setText(layer_info)

            # Update G-code preview if available
            self.update_gcode_preview(layer_num)
        else:
            # Default display when no layers available
            is_5axis_nonplanar = (hasattr(self, 'current_mode') and
                                self.current_mode in ['5-axis', 'non-planar'])
            if is_5axis_nonplanar:
                self.layer_label.setText(f"{value} / 0 | Progress: 0.0%")
            else:
                self.layer_label.setText(f"{value} / 0 | Z: 0.00mm | T: 0.00mm")

    def update_gcode_preview(self, layer_num):
        """Update 2D layer preview with matplotlib."""
        if hasattr(self, 'preview_axis') and hasattr(self, 'current_layers') and self.current_layers:
            try:
                # Clear previous plots but keep grid and build plate
                for artist in self.preview_axis.lines + self.preview_axis.collections:
                    if hasattr(artist, 'get_label') and artist.get_label() not in ['build_plate']:
                        artist.remove()

                if layer_num < len(self.current_layers):
                    if self.show_cumulative.isChecked():
                        # Show cumulative layers
                        self.render_2d_cumulative_layers(layer_num)
                    else:
                        # Show only current layer
                        self.render_2d_single_layer(layer_num)

                # Update title with layer info
                layer_data = self.current_layers[layer_num]
                z_height = layer_data.get('z_height', layer_num * 0.25)
                self.preview_axis.set_title(f'Layer {layer_num + 1}/{len(self.current_layers)} - Z: {z_height:.2f}mm',
                                          fontweight='bold')

                # Refresh the display
                self.gcode_plotter.draw()

            except Exception as e:
                print(f"Error updating 2D preview: {e}")

        elif hasattr(self, 'gcode_plotter') and hasattr(self.gcode_plotter, 'setText'):
            # Simple text fallback
            if hasattr(self, 'current_layers') and self.current_layers and layer_num < len(self.current_layers):
                layer_data = self.current_layers[layer_num]
                fallback_info = f"Layer {layer_num + 1}: "
                if 'polygons' in layer_data:
                    fallback_info += f"{len(layer_data['polygons'])} polygons"
                if 'toolpaths' in layer_data:
                    toolpath_counts = {k: len(v) for k, v in layer_data['toolpaths'].items() if v}
                    fallback_info += f", toolpaths: {toolpath_counts}"

                self.gcode_plotter.setText(f"2D Preview Available\n\n{fallback_info}\n\nInstall matplotlib for visual preview:\npip install matplotlib")
                print(f"Preview fallback: {fallback_info}")

    def render_2d_single_layer(self, layer_num):
        """Render a single layer in 2D using matplotlib."""
        if layer_num >= len(self.current_layers):
            return

        layer_data = self.current_layers[layer_num]

        # Check if we're in 3D mode
        if hasattr(self.preview_axis, 'zaxis'):  # 3D mode
            self.render_3d_single_layer(layer_num)
            return

        # 2D rendering
        # Render polygons as outlines
        if 'polygons' in layer_data:
            self.render_2d_polygons(layer_data['polygons'], '#FF8C00', 2.0, 1.0)  # Orange, thick lines

        # Render toolpaths
        if 'toolpaths' in layer_data:
            toolpaths = layer_data['toolpaths']

            # Perimeters - orange/red
            if 'perimeters' in toolpaths and self.show_perimeters.isChecked():
                self.render_2d_toolpaths(toolpaths['perimeters'], '#FF4500', 1.5)

            # Infill - blue/cyan
            if 'infill' in toolpaths and self.show_infill.isChecked():
                self.render_2d_toolpaths(toolpaths['infill'], '#00CED1', 1.0)

            # Travel moves - green (thin)
            if 'travel' in toolpaths and self.show_travels.isChecked():
                self.render_2d_toolpaths(toolpaths['travel'], '#32CD32', 0.5)

            # Support - purple
            if 'support' in toolpaths and self.show_supports.isChecked():
                self.render_2d_toolpaths(toolpaths['support'], '#9370DB', 1.0)

    def render_3d_single_layer(self, layer_num):
        """Render a single layer in 3D space."""
        if layer_num >= len(self.current_layers):
            return

        layer_data = self.current_layers[layer_num]

        # Get accurate Z-height - PRIORITIZE SLICING DATA
        z_height = layer_data.get('z_height')

        # Check for 5-axis non-planar layer data
        is_5axis_nonplanar = layer_data.get('mode') == '5axis_nonplanar'

        if z_height is not None:
            # Use the actual Z-height from slicing data (most accurate)
            pass  # z_height is already set correctly
        elif is_5axis_nonplanar:
            # For 5-axis non-planar: use plane_origin Z coordinate
            if 'plane_origin' in layer_data and isinstance(layer_data['plane_origin'], (list, tuple)) and len(layer_data['plane_origin']) >= 3:
                z_height = layer_data['plane_origin'][2]
                print(f"5-Axis Layer {layer_num}: Using plane_origin Z={z_height:.3f}")
            elif 'position' in layer_data:
                # Alternative: use position data
                if isinstance(layer_data['position'], (list, tuple)) and len(layer_data['position']) >= 3:
                    z_height = layer_data['position'][2]
                else:
                    z_height = layer_data['position']  # Single value
                print(f"5-Axis Layer {layer_num}: Using position Z={z_height:.3f}")
            else:
                # Fallback for 5-axis without position data
                z_height = layer_num * 0.25
                print(f"5-Axis Layer {layer_num}: Using fallback Z={z_height:.3f}")
        else:
            # Standard 3-axis layers: calculate based on mesh bounds - CORRECTED FORMULA
            print(f"Warning: No z_height in layer {layer_num} data, calculating...")
            if hasattr(self, 'mesh') and self.mesh is not None:
                bounds = self.mesh.bounds
                z_min = bounds[0][2]  # Minimum Z coordinate
                layer_height = getattr(self, 'layer_height_value', 0.25)
                # Correct formula: first layer starts at z_min + layer_height/2
                z_height = z_min + (layer_height / 2) + (layer_num * layer_height)
                print(f"Layer {layer_num}: Using calculated Z={z_height:.3f} (mesh z_min={z_min:.3f})")
            else:
                z_height = layer_num * 0.25  # Last resort fallback
                print(f"Layer {layer_num}: Using fallback Z={z_height:.3f}")

        # Render polygons as 3D outlines
        if 'polygons' in layer_data:
            if is_5axis_nonplanar:
                # For 5-axis non-planar: pass additional transformation data
                self.render_3d_polygons_5axis(layer_data['polygons'], layer_data, '#FF8C00', 2.0, 1.0)
            else:
                # Standard planar polygons
                self.render_3d_polygons(layer_data['polygons'], z_height, '#FF8C00', 2.0, 1.0)

        # Render toolpaths in 3D
        if 'toolpaths' in layer_data:
            toolpaths = layer_data['toolpaths']

            if 'perimeters' in toolpaths and self.show_perimeters.isChecked():
                self.render_3d_toolpaths(toolpaths['perimeters'], z_height, '#FF4500', 1.5)

            if 'infill' in toolpaths and self.show_infill.isChecked():
                self.render_3d_toolpaths(toolpaths['infill'], z_height, '#00CED1', 1.0)

            if 'travel' in toolpaths and self.show_travels.isChecked():
                self.render_3d_toolpaths(toolpaths['travel'], z_height, '#32CD32', 0.5)

            if 'support' in toolpaths and self.show_supports.isChecked():
                self.render_3d_toolpaths(toolpaths['support'], z_height, '#9370DB', 1.0)

    def render_2d_cumulative_layers(self, current_layer):
        """Render cumulative layers in 2D/3D with fading."""
        # Check if we should show all previous layers
        if hasattr(self, 'show_all_previous') and self.show_all_previous.isChecked():
            # Progressive build: show all layers from bottom to current
            start_layer = 0
            end_layer = min(len(self.current_layers), current_layer + 1)
            print(f"Progressive mode: showing layers 0 to {current_layer}")
        else:
            # Limited range mode
            layer_range = self.layer_range_spin.value()
            start_layer = max(0, current_layer - layer_range + 1)
            end_layer = min(len(self.current_layers), current_layer + 1)
            print(f"Range mode: showing layers {start_layer} to {current_layer}")

        # Check if we're in 3D mode
        is_3d = hasattr(self.preview_axis, 'zaxis')

        for i in range(start_layer, end_layer):
            if i < len(self.current_layers):
                # Calculate alpha based on how far back this layer is
                layer_distance = current_layer - i

                if hasattr(self, 'show_all_previous') and self.show_all_previous.isChecked():
                    # Progressive build mode: gradual fade from bottom to top
                    if i == current_layer:
                        alpha = 1.0  # Current layer fully opaque
                    else:
                        # Fade older layers more gradually for progressive build
                        total_layers = current_layer + 1
                        layer_position = i / max(1, total_layers - 1)
                        alpha = max(0.1, 0.3 + 0.5 * layer_position)  # Gradual fade from 0.3 to 0.8
                else:
                    # Limited range mode: more aggressive fade
                    alpha = 1.0 if i == current_layer else max(0.2, 1.0 - (layer_distance * 0.15))

                layer_data = self.current_layers[i]

                # Get accurate Z-height - PRIORITIZE SLICING DATA
                if is_3d:
                    z_height = layer_data.get('z_height')

                    # Check for 5-axis non-planar layer data
                    is_5axis_nonplanar = layer_data.get('mode') == '5axis_nonplanar'

                    if z_height is not None:
                        # Use the actual Z-height from slicing data (most accurate)
                        pass  # z_height is already set correctly
                    elif is_5axis_nonplanar:
                        # For 5-axis non-planar: use plane_origin Z coordinate
                        if 'plane_origin' in layer_data and isinstance(layer_data['plane_origin'], (list, tuple)) and len(layer_data['plane_origin']) >= 3:
                            z_height = layer_data['plane_origin'][2]
                        elif 'position' in layer_data:
                            # Alternative: use position data
                            if isinstance(layer_data['position'], (list, tuple)) and len(layer_data['position']) >= 3:
                                z_height = layer_data['position'][2]
                            else:
                                z_height = layer_data['position']  # Single value
                        else:
                            # Fallback for 5-axis without position data
                            z_height = i * 0.25
                    else:
                        # Standard 3-axis layers: calculate based on mesh bounds - CORRECTED FORMULA
                        layer_height = getattr(self, 'layer_height_value', 0.25)
                        z_min = getattr(self, 'z_min', -10.0)  # Model bottom
                        # Correct formula: first layer starts at z_min + layer_height/2
                        z_height = z_min + (layer_height / 2) + (i * layer_height)
                        if i == current_layer:  # Only print debug for current layer
                            print(f"Warning: No z_height for layer {i}, calculated {z_height:.3f}")
                else:
                    z_height = None

                # Render polygons with alpha
                if 'polygons' in layer_data:
                    if i == current_layer:
                        color = '#FF0000'  # Bright red for current layer
                    else:
                        color = self._get_progressive_color(i, len(self.current_layers))
                    width = 3.0 if i == current_layer else 1.5  # Increased thickness for better visibility

                    if is_3d:
                        # Check if this is a 5-axis non-planar layer
                        if is_5axis_nonplanar:
                            self.render_3d_polygons_5axis(layer_data['polygons'], layer_data, color, width, alpha)
                        else:
                            self.render_3d_polygons(layer_data['polygons'], z_height, color, width, alpha)
                    else:
                        self.render_2d_polygons(layer_data['polygons'], color, width, alpha)

                # Render toolpaths with alpha
                if 'toolpaths' in layer_data:
                    toolpaths = layer_data['toolpaths']

                    if 'perimeters' in toolpaths and self.show_perimeters.isChecked():
                        if i == current_layer:
                            color = '#FF0000'  # Bright red for current layer
                        else:
                            color = self._get_progressive_color(i, len(self.current_layers))
                        width = 3.0 if i == current_layer else 1.5  # Increased thickness for better visibility

                        if is_3d:
                            self.render_3d_toolpaths(toolpaths['perimeters'], z_height, color, width, alpha)
                        else:
                            self.render_2d_toolpaths(toolpaths['perimeters'], color, width, alpha)

                    if 'infill' in toolpaths and self.show_infill.isChecked():
                        color = '#00CED1' if i == current_layer else '#87CEEB'
                        width = 1.0 if i == current_layer else 0.7

                        if is_3d:
                            self.render_3d_toolpaths(toolpaths['infill'], z_height, color, width, alpha)
                        else:
                            self.render_2d_toolpaths(toolpaths['infill'], color, width, alpha)

    def render_2d_polygons(self, polygons, color, linewidth, alpha=1.0):
        """Render polygons as 2D outlines."""
        import matplotlib.pyplot as plt

        for polygon in polygons:
            try:
                # Get exterior coordinates
                if hasattr(polygon, 'exterior'):
                    coords = list(polygon.exterior.coords)
                elif hasattr(polygon, 'coords'):
                    coords = list(polygon.coords)
                elif isinstance(polygon, (list, tuple)):
                    coords = polygon
                else:
                    continue

                if len(coords) > 2:
                    # Extract X, Y coordinates
                    x_coords = [coord[0] for coord in coords]
                    y_coords = [coord[1] for coord in coords]

                    # Plot as closed polygon
                    self.preview_axis.plot(x_coords, y_coords, color=color, linewidth=linewidth, alpha=alpha)

            except Exception as e:
                print(f"Error rendering polygon: {e}")
                continue

    def render_2d_toolpaths(self, toolpaths, color, linewidth, alpha=1.0):
        """Render toolpaths as 2D lines."""
        for path_data in toolpaths:
            try:
                if isinstance(path_data, dict) and 'points' in path_data:
                    points = path_data['points']
                    if len(points) > 1:
                        # Extract coordinates
                        x_coords = []
                        y_coords = []

                        for point in points:
                            if isinstance(point, dict):
                                x_coords.append(point.get('x', 0))
                                y_coords.append(point.get('y', 0))
                            elif isinstance(point, (list, tuple)) and len(point) >= 2:
                                x_coords.append(point[0])
                                y_coords.append(point[1])

                        if len(x_coords) > 1:
                            # Plot as connected lines
                            self.preview_axis.plot(x_coords, y_coords, color=color,
                                                 linewidth=linewidth, alpha=alpha)

            except Exception as e:
                print(f"Error rendering toolpath: {e}")
                continue

    def _get_progressive_color(self, layer_idx, total_layers):
        """Generate progressive colors from blue (bottom) to red (top) for better layer contrast."""
        import colorsys

        # Calculate position in the progression (0.0 to 1.0)
        if total_layers <= 1:
            progress = 0.5
        else:
            progress = layer_idx / (total_layers - 1)

        # Color progression: Blue (240°) → Green (120°) → Red (0°)
        # Using HSV color space for smooth transitions
        hue = (1.0 - progress) * 240 / 360  # 240° to 0° (blue to red)
        saturation = 0.8  # High saturation for vivid colors
        value = 0.9  # High brightness for good visibility

        # Convert HSV to RGB
        r, g, b = colorsys.hsv_to_rgb(hue, saturation, value)

        # Convert to hex color
        return f'#{int(r*255):02x}{int(g*255):02x}{int(b*255):02x}'

    def render_3d_polygons(self, polygons, z_height, color, linewidth, alpha=1.0):
        """Render polygons as 3D outlines at specific Z height, confined to mesh bounds."""
        if not polygons:
            return

        # Get mesh bounds for filtering
        mesh_bounds = None
        z_min = None
        if hasattr(self, 'mesh') and self.mesh is not None:
            mesh_bounds = self.mesh.bounds
            z_min = mesh_bounds[0][2]  # Bottom of mesh

        # Don't render layers that are below Z=0 (build plate level)
        if z_height < 0.0:  # No layers below build plate
            return

        # Also don't render layers below mesh bottom with tolerance
        if z_min is not None and z_height < z_min - 0.01:
            return

        for polygon in polygons:
            try:
                # Get exterior coordinates
                if hasattr(polygon, 'exterior'):
                    coords = list(polygon.exterior.coords)
                elif hasattr(polygon, 'coords'):
                    coords = list(polygon.coords)
                elif isinstance(polygon, (list, tuple)):
                    coords = polygon
                else:
                    continue

                if len(coords) > 2:
                    # More aggressive mesh boundary confinement
                    if mesh_bounds is not None:
                        from shapely.geometry import Polygon as ShapelyPolygon
                        from shapely.ops import unary_union

                        try:
                            x_min, y_min = mesh_bounds[0][:2]
                            x_max, y_max = mesh_bounds[1][:2]

                            # Create mesh bounding box (no tolerance - strict confinement)
                            mesh_box = ShapelyPolygon([
                                (x_min, y_min), (x_max, y_min),
                                (x_max, y_max), (x_min, y_max)
                            ])

                            # Create polygon from coordinates
                            layer_poly = ShapelyPolygon([(coord[0], coord[1]) for coord in coords])

                            # Clip polygon to mesh bounds
                            clipped = layer_poly.intersection(mesh_box)

                            # Skip if intersection is too small or invalid
                            if clipped.is_empty or clipped.area < 0.1:
                                continue

                            # Get clipped coordinates
                            if hasattr(clipped, 'exterior'):
                                coords = [(x, y) for x, y in clipped.exterior.coords]
                            elif hasattr(clipped, 'geoms'):
                                # Handle multipolygon case - use largest polygon
                                largest = max(clipped.geoms, key=lambda p: p.area if hasattr(p, 'area') else 0)
                                if hasattr(largest, 'exterior'):
                                    coords = [(x, y) for x, y in largest.exterior.coords]
                                else:
                                    continue
                            else:
                                continue

                        except Exception as e:
                            # Fallback to original coordinates if clipping fails
                            pass

                    # Final check for minimum polygon size
                    if len(coords) < 3:
                        continue

                    # Extract X, Y coordinates and add Z
                    x_coords = [coord[0] for coord in coords]
                    y_coords = [coord[1] for coord in coords]
                    z_coords = [z_height] * len(coords)

                    # Plot as 3D line
                    self.preview_axis.plot(x_coords, y_coords, z_coords,
                                         color=color, linewidth=linewidth, alpha=alpha)

            except Exception as e:
                print(f"Error rendering 3D polygon: {e}")
                continue

    def render_3d_toolpaths(self, toolpaths, z_height, color, linewidth, alpha=1.0):
        """Render toolpaths as 3D lines at specific Z height."""
        for path_data in toolpaths:
            try:
                if isinstance(path_data, dict) and 'points' in path_data:
                    points = path_data['points']
                    if len(points) > 1:
                        # Extract coordinates
                        x_coords = []
                        y_coords = []
                        z_coords = []

                        for point in points:
                            if isinstance(point, dict):
                                x_coords.append(point.get('x', 0))
                                y_coords.append(point.get('y', 0))
                                # USE ACTUAL Z FROM TOOLPATH DATA if available, fallback to calculated
                                actual_z = point.get('z')
                                z_coords.append(actual_z if actual_z is not None else z_height)
                            elif isinstance(point, (list, tuple)) and len(point) >= 3:
                                x_coords.append(point[0])
                                y_coords.append(point[1])
                                z_coords.append(point[2])  # Use actual Z coordinate
                            elif isinstance(point, (list, tuple)) and len(point) >= 2:
                                x_coords.append(point[0])
                                y_coords.append(point[1])
                                z_coords.append(z_height)  # Fallback to calculated

                        if len(x_coords) > 1:
                            # Plot as 3D connected lines
                            self.preview_axis.plot(x_coords, y_coords, z_coords,
                                                 color=color, linewidth=linewidth, alpha=alpha)

            except Exception as e:
                print(f"Error rendering 3D toolpath: {e}")
                continue

    def render_3d_polygons_5axis(self, polygons, layer_data, color, linewidth, alpha=1.0):
        """Render 5-axis non-planar polygons with proper coordinate transformation and mesh confinement."""
        if not polygons:
            return

        import numpy as np

        # Get mesh bounds for filtering
        mesh_bounds = None
        z_min = None
        if hasattr(self, 'mesh') and self.mesh is not None:
            mesh_bounds = self.mesh.bounds
            z_min = mesh_bounds[0][2]  # Bottom of mesh

        # Get transformation data from layer
        plane_origin = layer_data.get('plane_origin', [0, 0, 0])
        direction = layer_data.get('direction', [0, 0, 1])
        rotation_matrix = layer_data.get('rotation_matrix')

        # Check if layer is below build plate (Z=0)
        layer_z = layer_data.get('z_height', plane_origin[2])
        if layer_z < 0.0:  # No layers below build plate
            return

        # Also check if below mesh bottom
        if z_min is not None and layer_z < z_min - 0.01:
            return

        for polygon in polygons:
            try:
                # Get exterior coordinates
                if hasattr(polygon, 'exterior'):
                    coords = list(polygon.exterior.coords)
                elif hasattr(polygon, 'coords'):
                    coords = list(polygon.coords)
                elif isinstance(polygon, (list, tuple)):
                    coords = polygon
                else:
                    continue

                if len(coords) > 2:
                    # Filter coordinates to ensure they're within reasonable mesh bounds
                    if mesh_bounds is not None:
                        x_min, y_min = mesh_bounds[0][:2]
                        x_max, y_max = mesh_bounds[1][:2]

                        # Add some tolerance for 5-axis operations (slightly more than regular)
                        tolerance = max((x_max - x_min), (y_max - y_min)) * 0.15
                        x_min_tol = x_min - tolerance
                        x_max_tol = x_max + tolerance
                        y_min_tol = y_min - tolerance
                        y_max_tol = y_max + tolerance

                        filtered_coords = []
                        for coord in coords:
                            x, y = coord[0], coord[1]
                            # Only include coordinates that are reasonably within mesh bounds
                            if (x_min_tol <= x <= x_max_tol and y_min_tol <= y <= y_max_tol):
                                filtered_coords.append(coord)

                        # Only render if we have enough valid coordinates
                        if len(filtered_coords) < 3:
                            continue
                        coords = filtered_coords

                    # Extract X, Y coordinates from 2D polygon
                    x_coords = [coord[0] for coord in coords]
                    y_coords = [coord[1] for coord in coords]

                    # For 5-axis non-planar: transform coordinates to slice plane
                    if rotation_matrix is not None and isinstance(rotation_matrix, (list, np.ndarray)):
                        # Convert to numpy array for transformation
                        if isinstance(rotation_matrix, list):
                            rotation_matrix = np.array(rotation_matrix)

                        # Create 3D points on the slice plane (Z=0 in plane coordinates)
                        plane_coords = np.array([[x, y, 0] for x, y in zip(x_coords, y_coords)])

                        # Transform to world coordinates
                        if rotation_matrix.shape == (3, 3):
                            # Apply rotation and translation
                            world_coords = plane_coords @ rotation_matrix.T + np.array(plane_origin)

                            x_coords = world_coords[:, 0].tolist()
                            y_coords = world_coords[:, 1].tolist()
                            z_coords = world_coords[:, 2].tolist()
                        else:
                            # Fallback: use plane origin Z for all points
                            z_coords = [plane_origin[2]] * len(coords)
                    else:
                        # Fallback: use plane origin Z for all points
                        z_coords = [plane_origin[2]] * len(coords)

                    # Plot as 3D line
                    self.preview_axis.plot(x_coords, y_coords, z_coords,
                                         color=color, linewidth=linewidth, alpha=alpha)

            except Exception as e:
                print(f"Error rendering 3D 5-axis polygon: {e}")
                continue

    def setup_2d_view(self):
        """Setup 2D top-down view."""
        self.preview_figure.clear()
        self.preview_axis = self.preview_figure.add_subplot(111)

        # Style the preview like a professional slicer
        self.preview_axis.set_facecolor('#f8f8f8')
        self.preview_axis.grid(True, alpha=0.3)
        self.preview_axis.set_aspect('equal')
        self.preview_axis.set_title('Layer Preview (2D Top View)', fontweight='bold')
        self.preview_axis.set_xlabel('X (mm)')
        self.preview_axis.set_ylabel('Y (mm)')

        # Add build plate outline
        build_size = 220  # 220x220mm build plate
        import matplotlib.pyplot as plt
        build_rect = plt.Rectangle((-build_size/2, -build_size/2), build_size, build_size,
                                 fill=False, edgecolor='gray', linewidth=2, linestyle='--', alpha=0.5)
        self.preview_axis.add_patch(build_rect)

        # Set initial view
        self.preview_axis.set_xlim(-build_size/2 - 10, build_size/2 + 10)
        self.preview_axis.set_ylim(-build_size/2 - 10, build_size/2 + 10)

        self.preview_figure.tight_layout()

    def setup_3d_view(self):
        """Setup 3D space view."""
        self.preview_figure.clear()
        self.preview_axis = self.preview_figure.add_subplot(111, projection='3d')

        # Style the 3D preview
        self.preview_axis.set_facecolor('#f8f8f8')
        self.preview_axis.grid(True, alpha=0.3)
        self.preview_axis.set_title('Layer Preview (3D Space)', fontweight='bold')
        self.preview_axis.set_xlabel('X (mm)')
        self.preview_axis.set_ylabel('Y (mm)')
        self.preview_axis.set_zlabel('Z (mm)')

        # Add build plate as 3D plane - use configured build plate settings
        build_plate_type = getattr(self, 'build_plate_type', 'square')
        build_x = getattr(self, 'build_plate_x', 220)
        build_y = getattr(self, 'build_plate_y', 210)
        build_diameter = getattr(self, 'build_plate_diameter', 200)

        if build_plate_type == 'round':
            # Create circular build plate
            theta = np.linspace(0, 2*np.pi, 50)
            r = np.linspace(0, build_diameter/2, 20)
            R, T = np.meshgrid(r, theta)
            xx = R * np.cos(T)
            yy = R * np.sin(T)
            zz = np.zeros_like(xx)
        else:
            # Rectangular build plate with X/Y dimensions
            x_vals = np.linspace(-build_x/2, build_x/2, 50)
            y_vals = np.linspace(-build_y/2, build_y/2, 50)
            xx, yy = np.meshgrid(x_vals, y_vals)
            zz = np.zeros_like(xx)

        self.preview_axis.plot_surface(xx, yy, zz, alpha=0.2, color='gray')

        # Add build plate boundary lines for better visibility
        if build_plate_type == 'round':
            # Circular boundary
            theta_boundary = np.linspace(0, 2*np.pi, 100)
            x_boundary = build_diameter/2 * np.cos(theta_boundary)
            y_boundary = build_diameter/2 * np.sin(theta_boundary)
            z_boundary = np.zeros_like(x_boundary)
            self.preview_axis.plot(x_boundary, y_boundary, z_boundary, color='darkgray', linewidth=2)
        else:
            # Rectangular boundary
            x_boundary = [-build_x/2, build_x/2, build_x/2, -build_x/2, -build_x/2]
            y_boundary = [-build_y/2, -build_y/2, build_y/2, build_y/2, -build_y/2]
            z_boundary = [0, 0, 0, 0, 0]
            self.preview_axis.plot(x_boundary, y_boundary, z_boundary, color='darkgray', linewidth=2)

        # Set initial 3D view based on build plate dimensions
        if build_plate_type == 'round':
            max_dim = build_diameter/2
        else:
            max_dim = max(build_x/2, build_y/2)

        self.preview_axis.set_xlim(-max_dim - 20, max_dim + 20)
        self.preview_axis.set_ylim(-max_dim - 20, max_dim + 20)

        # Set Z-axis limits based on mesh dimensions
        if hasattr(self, 'mesh') and self.mesh is not None:
            z_min, z_max = self.mesh.bounds[0][2], self.mesh.bounds[1][2]
            z_padding = (z_max - z_min) * 0.1  # 10% padding
            self.preview_axis.set_zlim(z_min - z_padding, z_max + z_padding)
        else:
            self.preview_axis.set_zlim(-5, 50)  # Fallback for typical print height range

        # Set nice 3D viewing angle
        self.preview_axis.view_init(elev=30, azim=45)

        self.preview_figure.tight_layout()

    def update_build_plate_type(self, plate_type):
        """Update build plate type and refresh 3D view."""
        self.build_plate_type = plate_type.lower()

        # Update Preview tab (3D layer view)
        if hasattr(self, 'preview_axis') and hasattr(self.preview_axis, 'zaxis'):
            self.setup_3d_view()  # Refresh 3D view with new build plate
            if hasattr(self, 'current_layers'):
                # Re-render current layer if available
                current_layer = getattr(self, 'current_layer_idx', 0)
                self.update_gcode_preview(current_layer)

        # Update Prepare tab (model view)
        if hasattr(self, 'model_plotter') and hasattr(self.model_plotter, 'clear'):
            self.model_plotter.clear()
            self.add_build_plate(self.model_plotter)
            if hasattr(self, 'mesh') and self.mesh is not None:
                self._redisplay_model()

    def update_build_plate_dimensions(self):
        """Update build plate dimensions and refresh all views."""
        # Store current dimensions
        self.build_plate_x = self.build_plate_x_spin.value()
        self.build_plate_y = self.build_plate_y_spin.value()
        self.build_plate_diameter = self.build_plate_diameter_spin.value()

        # Update Preview tab (3D layer view)
        if hasattr(self, 'preview_axis') and hasattr(self.preview_axis, 'zaxis'):
            self.setup_3d_view()  # Refresh 3D view with new build plate
            if hasattr(self, 'current_layers'):
                # Re-render current layer if available
                current_layer = getattr(self, 'current_layer_idx', 0)
                self.update_gcode_preview(current_layer)

        # Update Prepare tab (model view)
        if hasattr(self, 'model_plotter') and hasattr(self.model_plotter, 'clear'):
            self.model_plotter.clear()
            self.add_build_plate(self.model_plotter)
            if hasattr(self, 'mesh') and self.mesh is not None:
                self._redisplay_model()

    def _redisplay_model(self):
        """Re-display the model in the Prepare tab."""
        try:
            import pyvista as pv
            import numpy as np

            # Convert trimesh to pyvista for model display
            pv_mesh = pv.wrap(self.mesh.vertices)
            if self.mesh.faces is not None and len(self.mesh.faces) > 0:
                # Create proper mesh with faces
                faces_with_count = np.column_stack([
                    np.full(len(self.mesh.faces), 3),
                    self.mesh.faces
                ]).flatten()
                pv_mesh = pv.PolyData(self.mesh.vertices, faces_with_count)

            # Add the mesh with professional visualization
            self.model_plotter.add_mesh(pv_mesh, color='lightblue', show_edges=True, opacity=0.9)

            # Reset camera to show the whole model
            self.model_plotter.reset_camera()
            self.model_plotter.camera_position = 'iso'

        except Exception as e:
            print(f"Error redisplaying model: {e}")

    def update_a_limits(self):
        """Update A-axis rotation limits."""
        min_val = self.a_min_spin.value()
        max_val = self.a_max_spin.value()

        # Ensure min <= max
        if min_val > max_val:
            if self.sender() == self.a_min_spin:
                max_val = min_val
                self.a_max_spin.setValue(max_val)
            else:
                min_val = max_val
                self.a_min_spin.setValue(min_val)

        # Update spinbox and slider ranges
        self.a_axis_spin.setRange(min_val, max_val)
        self.a_axis_slider.setRange(min_val, max_val)

        # Constrain current value to new limits
        current_val = self.a_axis_spin.value()
        if current_val < min_val:
            self.a_axis_spin.setValue(min_val)
        elif current_val > max_val:
            self.a_axis_spin.setValue(max_val)

    def update_b_limits(self):
        """Update B-axis rotation limits."""
        min_val = self.b_min_spin.value()
        max_val = self.b_max_spin.value()

        # Ensure min <= max
        if min_val > max_val:
            if self.sender() == self.b_min_spin:
                max_val = min_val
                self.b_max_spin.setValue(max_val)
            else:
                min_val = max_val
                self.b_min_spin.setValue(min_val)

        # Update spinbox and slider ranges
        self.b_axis_spin.setRange(min_val, max_val)
        self.b_axis_slider.setRange(min_val, max_val)

        # Constrain current value to new limits
        current_val = self.b_axis_spin.value()
        if current_val < min_val:
            self.b_axis_spin.setValue(min_val)
        elif current_val > max_val:
            self.b_axis_spin.setValue(max_val)

    def update_a_axis_rotation(self, angle):
        """Update A-axis rotation and apply to model visualization."""
        self.a_axis_angle = angle
        if hasattr(self, 'current_layers'):
            # Re-render with new rotation
            current_layer = getattr(self, 'current_layer_idx', 0)
            self.update_gcode_preview(current_layer)

    def update_b_axis_rotation(self, angle):
        """Update B-axis rotation and apply to model visualization."""
        self.b_axis_angle = angle
        if hasattr(self, 'current_layers'):
            # Re-render with new rotation
            current_layer = getattr(self, 'current_layer_idx', 0)
            self.update_gcode_preview(current_layer)

    def update_3d_axis_limits(self):
        """Update 3D axis limits based on current mesh dimensions."""
        if (hasattr(self, 'preview_axis') and
            hasattr(self.preview_axis, 'zaxis') and
            hasattr(self, 'mesh') and
            self.mesh is not None):

            # Get mesh bounds for Z-axis
            z_min, z_max = self.mesh.bounds[0][2], self.mesh.bounds[1][2]
            z_padding = (z_max - z_min) * 0.1  # 10% padding

            # Update Z-axis limits
            self.preview_axis.set_zlim(z_min - z_padding, z_max + z_padding)

            # Refresh the plot
            if hasattr(self, 'preview_canvas'):
                self.preview_canvas.draw()

    def on_view_mode_changed(self):
        """Handle switching between 2D and 3D view modes."""
        if hasattr(self, 'preview_figure'):
            if self.view_2d.isChecked():
                self.setup_2d_view()
                print("Switched to 2D top view")
            else:
                self.setup_3d_view()
                print("Switched to 3D space view")

            # Refresh current layer if available
            if hasattr(self, 'layer_slider') and hasattr(self, 'current_layers') and self.current_layers:
                current_layer = self.layer_slider.value()
                self.update_gcode_preview(current_layer)
            else:
                self.gcode_plotter.draw()

    def render_cumulative_layers(self, current_layer):
        """Render all layers up to the current layer with opacity fade."""
        if not hasattr(self, 'current_layers') or not self.current_layers:
            return

        layer_range = self.layer_range_spin.value()
        start_layer = max(0, current_layer - layer_range + 1)
        end_layer = min(len(self.current_layers), current_layer + 1)

        print(f"Rendering cumulative layers {start_layer} to {end_layer-1} (current: {current_layer})")

        for i in range(start_layer, end_layer):
            if i < len(self.current_layers):
                # Calculate opacity based on how far back this layer is
                layer_distance = current_layer - i
                base_opacity = 1.0 if i == current_layer else 0.3
                fade_factor = max(0.1, 1.0 - (layer_distance * 0.15))  # Fade older layers
                layer_opacity = base_opacity * fade_factor

                self.render_single_layer(i, layer_opacity, is_current=(i == current_layer))

    def render_single_layer(self, layer_num, opacity=0.8, is_current=True):
        """Render a single layer with specified opacity and styling."""
        try:
            import pyvista as pv
            import numpy as np

            # Get layer data
            if layer_num >= len(self.current_layers):
                return  # Skip invalid layer indices

            layer_data = self.current_layers[layer_num]

            # Simplified layer validation - prioritize 5-axis polygon format
            is_valid_layer = False
            z_height = 0

            if isinstance(layer_data, dict):
                # Check for 5-axis non-planar format FIRST (this is what was working before)
                if 'polygons' in layer_data:
                    polygons = layer_data['polygons']
                    if polygons and len(polygons) > 0:
                        # Extract z-height for 5-axis non-planar
                        if 'position' in layer_data and isinstance(layer_data['position'], (list, tuple)) and len(layer_data['position']) >= 3:
                            z_height = layer_data['position'][2]
                        elif 'z_height' in layer_data:
                            z_height = layer_data['z_height']
                        else:
                            z_height = layer_num * self.layer_height.value()

                        # For 5-axis non-planar, render polygons with enhanced styling
                        self._render_5axis_polygons(layer_data, z_height, opacity, is_current)
                        is_valid_layer = True

                # Check for 3-axis format with toolpaths (secondary)
                elif 'toolpaths' in layer_data:
                    toolpaths = layer_data['toolpaths']
                    if isinstance(toolpaths, dict) and any(len(paths) > 0 for paths in toolpaths.values()):
                        # Extract z-height for 3-axis format
                        if 'z_height' in layer_data:
                            z_height = layer_data['z_height']
                        elif 'position' in layer_data and isinstance(layer_data['position'], (list, tuple)) and len(layer_data['position']) >= 3:
                            z_height = layer_data['position'][2]  # Z coordinate from 5-axis position
                        else:
                            z_height = layer_num * self.layer_height.value()

                        self._render_layer_with_thickness(toolpaths, z_height, opacity, is_current)
                        is_valid_layer = True

                # Check for alternative toolpath formats (tertiary)
                elif 'position' in layer_data or 'chunk_index' in layer_data:
                    # Try to find toolpaths in different possible locations
                    possible_toolpaths = None

                    # Look for toolpaths in various possible locations
                    if 'paths' in layer_data:
                        possible_toolpaths = layer_data['paths']
                    elif 'moves' in layer_data:
                        possible_toolpaths = layer_data['moves']
                    elif 'segments' in layer_data:
                        possible_toolpaths = layer_data['segments']

                    if possible_toolpaths and isinstance(possible_toolpaths, (dict, list)):
                        # Try to convert to standard toolpath format
                        if isinstance(possible_toolpaths, dict):
                            toolpaths = possible_toolpaths
                        else:
                            # Convert list format to dict format
                            toolpaths = {'general': possible_toolpaths}

                        # Get position for rendering
                        if 'position' in layer_data and isinstance(layer_data['position'], (list, tuple)) and len(layer_data['position']) >= 3:
                            z_height = layer_data['position'][2]
                        else:
                            z_height = layer_num * self.layer_height.value()

                        self._render_layer_with_thickness(toolpaths, z_height, opacity, is_current)
                        is_valid_layer = True

            if not is_valid_layer:
                # Only log format errors occasionally to reduce spam
                if layer_num % 50 == 0:  # Log every 50th invalid layer
                    layer_keys = list(layer_data.keys()) if isinstance(layer_data, dict) else "not_dict"
                    print(f"Invalid layer data format for layer {layer_num} (logging every 50th) - keys: {layer_keys}")
                elif is_current:
                    # Always log for current layer if user is actively viewing it
                    layer_keys = list(layer_data.keys()) if isinstance(layer_data, dict) else "not_dict"
                    print(f"Current layer {layer_num} has invalid format - keys: {layer_keys}")

        except Exception as e:
            print(f"Error rendering layer {layer_num}: {e}")

    def _render_layer_with_thickness(self, toolpaths_dict, z_height, opacity, is_current):
        """Render toolpaths with proper layer thickness visualization."""
        import pyvista as pv
        import numpy as np

        layer_thickness = self.layer_height.value()

        # Only print debug info for current layer to reduce log spam
        if is_current:
            print(f"Rendering layer at z={z_height:.3f} (thickness: {layer_thickness:.3f}, opacity: {opacity:.2f})")

        for path_type, paths in toolpaths_dict.items():
            if not self._should_show_path_type(path_type):
                continue

            if not paths:  # Skip empty path lists
                continue

            base_color = self.get_path_color(path_type)
            line_width = self.get_path_width(path_type)

            # Adjust appearance for current vs previous layers
            if is_current:
                # Current layer: full color, slightly larger
                color = base_color
                width_multiplier = 1.2
            else:
                # Previous layers: more muted
                color = self._adjust_color_brightness(base_color, 0.7)
                width_multiplier = 0.8

            actual_width = line_width * width_multiplier

            for path_data in paths:
                try:
                    if isinstance(path_data, dict) and 'points' in path_data:
                        points = path_data['points']
                        if len(points) > 1:
                            # Create path points at the layer height
                            path_points = []

                            for point in points:
                                if isinstance(point, dict):
                                    x = point.get('x', 0)
                                    y = point.get('y', 0)
                                    path_points.append([x, y, z_height])

                            if len(path_points) > 1:
                                # Create the extrusion path as a tube
                                center_array = np.array(path_points)

                                if len(center_array) > 1:
                                    try:
                                        # Use larger, more visible radius for toolpaths
                                        visible_radius = max(0.2, actual_width)  # Minimum 0.2mm radius for visibility
                                        line = pv.Spline(center_array)
                                        tube = line.tube(radius=visible_radius, n_sides=6)  # Reduced sides for performance
                                        self.gcode_plotter.add_mesh(tube, color=color, opacity=opacity)
                                        if is_current:
                                            print(f"  Added toolpath tube with radius {visible_radius}")
                                    except Exception as tube_e:
                                        # Fallback to simple line if tube creation fails
                                        line = pv.Line(center_array[0], center_array[-1])
                                        self.gcode_plotter.add_mesh(line, color=color, opacity=opacity, line_width=4)
                                        if is_current:
                                            print(f"  Toolpath tube failed, used line: {tube_e}")

                except Exception as e:
                    # Reduce error logging for non-current layers
                    if is_current:
                        print(f"Error rendering path in {path_type}: {e}")
                    continue

    def _adjust_color_brightness(self, color_name, factor):
        """Adjust color brightness for previous layers."""
        # Convert color name to RGB and adjust brightness
        color_map = {
            '#FF8C00': (255, 140, 0),     # Dark orange -> muted
            '#FF4500': (255, 69, 0),      # Red orange -> muted
            '#00CED1': (0, 206, 209),     # Dark turquoise -> muted
            '#9370DB': (147, 112, 219),   # Medium purple -> muted
            '#32CD32': (50, 205, 50),     # Lime green -> muted
            '#FFD700': (255, 215, 0),     # Gold -> muted
            '#FF1493': (255, 20, 147)     # Deep pink -> muted
        }

        if color_name in color_map:
            r, g, b = color_map[color_name]
            # Reduce brightness and saturation for previous layers
            r = int(r * factor + 128 * (1 - factor))  # Blend with gray
            g = int(g * factor + 128 * (1 - factor))
            b = int(b * factor + 128 * (1 - factor))
            return f"#{r:02x}{g:02x}{b:02x}"
        else:
            return color_name  # Return original if not in map


    def _render_slicer_toolpaths(self, toolpaths_dict, z_height):
        """Render toolpaths from our slicer engine format."""
        import pyvista as pv
        import numpy as np

        print(f"Rendering toolpaths for z={z_height}: {list(toolpaths_dict.keys())}")

        for path_type, paths in toolpaths_dict.items():
            if not self._should_show_path_type(path_type):
                continue

            color = self.get_path_color(path_type)
            line_width = self.get_path_width(path_type)

            print(f"Rendering {len(paths)} {path_type} paths")

            for path_data in paths:
                try:
                    # Extract points from the slicer toolpath format
                    if isinstance(path_data, dict) and 'points' in path_data:
                        points = path_data['points']
                        path_points = []

                        for point in points:
                            if isinstance(point, dict):
                                x = point.get('x', 0)
                                y = point.get('y', 0)
                                z = point.get('z', z_height)
                                path_points.append([x, y, z])
                            else:
                                # Fallback for other point formats
                                path_points.append(point)

                        if len(path_points) > 1:
                            path_array = np.array(path_points)

                            # Ensure we have 3D coordinates
                            if path_array.shape[1] < 3:
                                z_coords = np.full((len(path_array), 1), z_height)
                                path_array = np.column_stack([path_array, z_coords])

                            # Create tube for extrusion visualization
                            if len(path_array) > 1:
                                line = pv.Spline(path_array)
                                tube = line.tube(radius=line_width)
                                self.gcode_plotter.add_mesh(tube, color=color, opacity=0.8)

                except Exception as e:
                    print(f"Error rendering path in {path_type}: {e}")
                    continue

    def _render_5axis_polygons(self, layer_data, z_height, opacity, is_current):
        """Render 5-axis non-planar polygons with proper transformation and styling."""
        import pyvista as pv
        import numpy as np

        polygons = layer_data['polygons']

        # Only print debug info for current layer to reduce log spam
        if is_current:
            print(f"Rendering {len(polygons)} 5-axis polygons at z={z_height:.3f} (opacity: {opacity:.2f})")

        # Get transformation matrix and direction for 5-axis rendering
        rotation_matrix = layer_data.get('rotation_matrix')
        position = layer_data.get('position', [0, 0, z_height])
        direction = layer_data.get('direction', [0, 0, 1])

        # Color based on current vs previous layers with better progression
        if is_current:
            base_color = '#FF0000'  # Bright red for current layer
            line_width = 2.5  # Thick for current layer
        else:
            # Progressive color from blue (bottom) to red (top) for better contrast
            base_color = self._get_progressive_color(layer_num, len(self.current_layers) if hasattr(self, 'current_layers') else 100)
            line_width = 1.8  # Thicker lines for better visibility

        # Performance optimization: limit number of polygons rendered
        max_polygons = 100 if is_current else 50  # Moderate limits for performance
        polygons_to_render = polygons[:max_polygons]

        for i, polygon in enumerate(polygons_to_render):
            try:
                # Get exterior coordinates
                if hasattr(polygon, 'exterior'):
                    coords = list(polygon.exterior.coords)
                elif hasattr(polygon, 'coords'):
                    coords = list(polygon.coords)
                elif isinstance(polygon, (list, tuple)) and len(polygon) > 0:
                    coords = polygon
                else:
                    continue

                # Skip very small polygons for performance
                if len(coords) < 3:
                    continue

                if len(coords) > 2:
                    # Convert to 3D path points
                    path_points = []
                    for coord in coords:
                        if len(coord) >= 2:
                            # Apply 5-axis transformation if available
                            local_point = np.array([coord[0], coord[1], 0])
                            if (rotation_matrix is not None and
                                isinstance(rotation_matrix, np.ndarray) and
                                rotation_matrix.shape == (3, 3)):
                                transformed_point = rotation_matrix @ local_point
                            else:
                                transformed_point = local_point

                            # Add position offset
                            final_point = transformed_point + np.array(position)
                            path_points.append(final_point)

                    if len(path_points) > 1:
                        # Create closed polygon path
                        path_array = np.array(path_points)

                        # Classify as perimeter or infill for filtering
                        path_type = 'perimeter' if i < 3 else 'infill'
                        if not self._should_show_path_type(path_type):
                            continue

                        try:
                            # Performance-optimized rendering based on layer importance
                            # Use much larger, visible radius for tubes
                            tube_radius = 0.5 if is_current else 0.3  # Much larger for visibility

                            if is_current:
                                # Current layer: high-quality tubes
                                if len(path_array) > 2:
                                    # Close polygon by adding first point at end if needed
                                    if not np.allclose(path_array[0], path_array[-1]):
                                        path_array = np.vstack([path_array, path_array[0]])
                                    line = pv.Spline(path_array)
                                    tube = line.tube(radius=tube_radius, n_sides=8)
                                    self.gcode_plotter.add_mesh(tube, color=base_color, opacity=opacity)
                                    if is_current:
                                        print(f"  Added current layer tube with radius {tube_radius}")
                                else:
                                    line = pv.Line(path_array[0], path_array[-1])
                                    self.gcode_plotter.add_mesh(line, color=base_color, opacity=opacity, line_width=6)
                            else:
                                # Previous layers: simplified tubes for performance
                                if len(path_array) > 2:
                                    # Close polygon by adding first point at end if needed
                                    if not np.allclose(path_array[0], path_array[-1]):
                                        path_array = np.vstack([path_array, path_array[0]])
                                    line = pv.Spline(path_array)
                                    tube = line.tube(radius=tube_radius, n_sides=6)  # Simpler tubes
                                    self.gcode_plotter.add_mesh(tube, color=base_color, opacity=opacity)
                                else:
                                    line = pv.Line(path_array[0], path_array[-1])
                                    self.gcode_plotter.add_mesh(line, color=base_color, opacity=opacity, line_width=4)

                        except Exception as render_e:
                            # Minimal fallback with debugging
                            if is_current:
                                print(f"  Tube creation failed: {render_e}, using fallback line")
                            try:
                                line = pv.Line(path_array[0], path_array[-1])
                                self.gcode_plotter.add_mesh(line, color=base_color, opacity=opacity, line_width=3)
                                if is_current:
                                    print(f"  Added fallback line from {path_array[0]} to {path_array[-1]}")
                            except Exception as fallback_e:
                                if is_current:
                                    print(f"  Even fallback failed: {fallback_e}")
                                continue

            except Exception as e:
                # Reduce error logging for non-current layers
                if is_current:
                    print(f"Error rendering 5-axis polygon {i}: {e}")
                continue

    def _render_layer_polygons(self, polygons, z_height):
        """Render layer polygons when toolpaths aren't available (3-axis fallback)."""
        import pyvista as pv
        import numpy as np

        print(f"Rendering {len(polygons)} polygons for z={z_height}")

        for i, polygon in enumerate(polygons):
            try:
                # Get exterior coordinates
                if hasattr(polygon, 'exterior'):
                    coords = list(polygon.exterior.coords)
                elif hasattr(polygon, 'coords'):
                    coords = list(polygon.coords)
                else:
                    continue

                if len(coords) > 2:
                    # Convert to 3D path
                    path_points = [[coord[0], coord[1], z_height] for coord in coords]
                    path_array = np.array(path_points)

                    # Classify as perimeter (simple heuristic)
                    path_type = 'perimeter' if i < 3 else 'infill'

                    if not self._should_show_path_type(path_type):
                        continue

                    color = self.get_path_color(path_type)
                    line_width = self.get_path_width(path_type)

                    # Create visualization
                    if len(path_array) > 1:
                        line = pv.Spline(path_array)
                        tube = line.tube(radius=line_width)
                        self.gcode_plotter.add_mesh(tube, color=color, opacity=0.7)

            except Exception as e:
                print(f"Error rendering polygon {i}: {e}")
                continue

    def _render_demo_paths(self, layer_num):
        """Render demonstration paths when no real data is available."""
        import pyvista as pv
        import numpy as np

        z_height = layer_num * self.layer_height.value()

        # Create simple concentric squares for demonstration
        center_x, center_y = 0, 0

        # Only show if perimeters are enabled
        if self.show_perimeters.isChecked():
            for i in range(3):  # 3 perimeters
                size = 30 - i * 8
                square_points = [
                    [center_x - size/2, center_y - size/2, z_height],
                    [center_x + size/2, center_y - size/2, z_height],
                    [center_x + size/2, center_y + size/2, z_height],
                    [center_x - size/2, center_y + size/2, z_height],
                    [center_x - size/2, center_y - size/2, z_height]  # Close the square
                ]

                path_array = np.array(square_points)
                color = self.get_path_color('perimeter')
                line_width = self.get_path_width('perimeter')

                line = pv.Spline(path_array)
                tube = line.tube(radius=line_width)
                self.gcode_plotter.add_mesh(tube, color=color, opacity=0.8)

        # Add some infill lines if enabled
        if self.show_infill.isChecked():
            for x in np.arange(-10, 11, 4):
                infill_points = [[x, -10, z_height], [x, 10, z_height]]
                path_array = np.array(infill_points)
                color = self.get_path_color('infill')
                line_width = self.get_path_width('infill')

                line = pv.Spline(path_array)
                tube = line.tube(radius=line_width)
                self.gcode_plotter.add_mesh(tube, color=color, opacity=0.7)





    def _should_show_path_type(self, path_type):
        """Check if path type should be displayed based on checkboxes."""
        if path_type in ['perimeter', 'external_perimeter'] and not self.show_perimeters.isChecked():
            return False
        if path_type == 'infill' and not self.show_infill.isChecked():
            return False
        if path_type == 'travel' and not self.show_travels.isChecked():
            return False
        if path_type == 'support' and not self.show_supports.isChecked():
            return False
        return True

    def get_layer_height(self, layer_num):
        """Get height for specific layer."""
        return layer_num * self.layer_height.value()

    def get_path_width(self, path_type):
        """Get line width for different path types."""
        widths = {
            'perimeter': 0.2,
            'external_perimeter': 0.25,
            'infill': 0.15,
            'support': 0.1,
            'travel': 0.05
        }
        return widths.get(path_type, 0.2)

    def update_preview_display(self):
        """Update preview display when view options change."""
        if hasattr(self, 'layer_slider'):
            current_layer = self.layer_slider.value()
            self.update_gcode_preview(current_layer)

    def toggle_animation(self):
        """Toggle layer animation playback."""
        if self.is_animating:
            self.animation_timer.stop()
            self.play_button.setText("▶")
            self.is_animating = False
        else:
            # Start animation
            speed = self.speed_slider.value() * 100  # Convert to milliseconds
            self.animation_timer.start(1000 // speed)  # FPS based on speed
            self.play_button.setText("⏸")
            self.is_animating = True

    def animate_layer(self):
        """Animate through layers."""
        if hasattr(self, 'layer_slider') and hasattr(self, 'current_layers'):
            current = self.layer_slider.value()
            max_layer = len(self.current_layers) - 1 if self.current_layers else 0

            if current >= max_layer:
                # Reset to beginning
                self.layer_slider.setValue(0)
            else:
                self.layer_slider.setValue(current + 1)

    def get_path_color(self, path_type):
        """Get color for different path types (like Orca's color coding)."""
        colors = {
            'perimeter': '#FF8C00',        # Dark orange
            'external_perimeter': '#FF4500',  # Red orange
            'infill': '#00CED1',           # Dark turquoise
            'support': '#9370DB',          # Medium purple
            'travel': '#32CD32',           # Lime green
            'bridge': '#FFD700',           # Gold
            'overhang': '#FF1493'          # Deep pink
        }
        return colors.get(path_type, '#4169E1')  # Royal blue default

    def create_status_bar(self):
        """Create status bar with key information."""
        self.statusbar = QStatusBar()
        self.setStatusBar(self.statusbar)

        # Status label
        self.status_label = QLabel("Ready")
        self.statusbar.addWidget(self.status_label)

        # Mode indicator
        self.mode_indicator = QLabel("Mode: 3-Axis")
        self.statusbar.addPermanentWidget(self.mode_indicator)

    def create_menu_bar(self):
        """Create simple menu bar."""
        menubar = self.menuBar()

        # File menu
        file_menu = menubar.addMenu('File')

        load_action = QAction('Load Model...', self)
        load_action.triggered.connect(self.load_model)
        file_menu.addAction(load_action)

        file_menu.addSeparator()

        exit_action = QAction('Exit', self)
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        # Help menu
        help_menu = menubar.addMenu('Help')

        about_action = QAction('About', self)
        about_action.triggered.connect(self.show_about)
        help_menu.addAction(about_action)

    def on_mode_changed(self):
        """Handle slicing mode change."""
        if self.mode_3axis.isChecked():
            self.current_mode = "3axis"
            self.mode_indicator.setText("Mode: 3-Axis")
        elif self.mode_3plus2.isChecked():
            self.current_mode = "3plus2"
            self.mode_indicator.setText("Mode: 3+2 Indexed")
        elif self.mode_5axis.isChecked():
            self.current_mode = "5axis"
            self.mode_indicator.setText("Mode: 5-Axis Continuous")

        self.log_message(f"Slicing mode changed to: {self.current_mode}")

    def load_model(self):
        """Load a 3D model file."""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Load 3D Model",
            "",
            "3D Files (*.stl *.obj *.3mf);;STL Files (*.stl);;OBJ Files (*.obj);;3MF Files (*.3mf)"
        )

        if file_path:
            try:
                # Load mesh
                self.mesh = trimesh.load(file_path)
                self.original_mesh = self.mesh.copy()

                # Update model info
                vertices = len(self.mesh.vertices)
                faces = len(self.mesh.faces)
                bounds = self.mesh.bounds
                size = bounds[1] - bounds[0]

                info_text = f"Vertices: {vertices:,} | Faces: {faces:,} | Size: {size[0]:.1f}×{size[1]:.1f}×{size[2]:.1f}mm"
                self.model_info.setText(info_text)

                # Display in Prepare tab (model viewer)
                self.display_model_in_viewer()

                # Finish loading
                self.finish_load_model(file_path)

            except Exception as e:
                print(f"Model loading error: {e}")

    def display_model_in_viewer(self):
        """Display loaded model in the viewer (PyVista or matplotlib fallback)."""
        if not hasattr(self, 'mesh') or self.mesh is None:
            return

        try:
            if hasattr(self, 'use_matplotlib_viewer') and self.use_matplotlib_viewer:
                # Use matplotlib 3D viewer
                self.display_model_matplotlib()
            elif hasattr(self, 'model_plotter') and hasattr(self.model_plotter, 'add_mesh'):
                # Use PyVista viewer
                self.display_model_pyvista()
            else:
                print("No 3D viewer available")
        except Exception as e:
            print(f"Error displaying model: {e}")

    def display_model_pyvista(self):
        """Display model using PyVista viewer."""
        try:
            # Clear existing content in Prepare tab
            self.model_plotter.clear()

            # Re-add build plate
            self.add_build_plate(self.model_plotter)

            # Convert trimesh to pyvista for model display
            import pyvista as pv
            pv_mesh = pv.wrap(self.mesh.vertices)
            if self.mesh.faces is not None and len(self.mesh.faces) > 0:
                # Create proper mesh with faces
                faces_with_count = np.column_stack([
                    np.full(len(self.mesh.faces), 3),
                    self.mesh.faces
                ]).flatten()
                pv_mesh = pv.PolyData(self.mesh.vertices, faces_with_count)

            # Add the mesh with Orca-like visualization
            self.model_plotter.add_mesh(pv_mesh, color='lightblue', show_edges=True, opacity=0.9)

            # Reset camera to show the whole model (like Orca's auto-fit)
            self.model_plotter.reset_camera()

            # Set camera to isometric view (like Orca default)
            self.model_plotter.camera_position = 'iso'

            print("Model displayed in PyVista viewer")

        except Exception as e:
            print(f"Error displaying model in PyVista: {e}")

    def display_model_matplotlib(self):
        """Display model using matplotlib 3D viewer."""
        try:
            # Clear the axes
            self.model_ax.clear()

            # Set up the 3D plot
            self.model_ax.set_xlabel('X (mm)')
            self.model_ax.set_ylabel('Y (mm)')
            self.model_ax.set_zlabel('Z (mm)')
            self.model_ax.set_facecolor('white')

            # Get mesh data
            vertices = self.mesh.vertices
            faces = self.mesh.faces

            # Plot the mesh as triangular surfaces
            if faces is not None and len(faces) > 0:
                # Sample faces for performance (limit to 1000 faces)
                if len(faces) > 1000:
                    face_indices = np.random.choice(len(faces), 1000, replace=False)
                    sample_faces = faces[face_indices]
                else:
                    sample_faces = faces

                # Create triangular patches
                for face in sample_faces:
                    triangle = vertices[face]
                    # Plot triangle edges
                    for i in range(3):
                        j = (i + 1) % 3
                        self.model_ax.plot3D(
                            [triangle[i][0], triangle[j][0]],
                            [triangle[i][1], triangle[j][1]],
                            [triangle[i][2], triangle[j][2]],
                            'b-', alpha=0.6, linewidth=0.5
                        )

            # Plot build plate
            self.add_build_plate_matplotlib()

            # Set equal aspect ratio
            bounds = self.mesh.bounds
            max_range = np.array([bounds[1][0] - bounds[0][0],
                                 bounds[1][1] - bounds[0][1],
                                 bounds[1][2] - bounds[0][2]]).max() / 2.0

            mid_x = (bounds[1][0] + bounds[0][0]) * 0.5
            mid_y = (bounds[1][1] + bounds[0][1]) * 0.5
            mid_z = (bounds[1][2] + bounds[0][2]) * 0.5

            self.model_ax.set_xlim(mid_x - max_range, mid_x + max_range)
            self.model_ax.set_ylim(mid_y - max_range, mid_y + max_range)
            self.model_ax.set_zlim(mid_z - max_range, mid_z + max_range)

            # Refresh the canvas
            self.model_canvas.draw()

            print("Model displayed in matplotlib 3D viewer")

        except Exception as e:
            print(f"Error displaying model in matplotlib: {e}")

    def add_build_plate_matplotlib(self):
        """Add build plate to matplotlib viewer."""
        try:
            # Get build plate dimensions
            if hasattr(self, 'build_plate_type') and self.build_plate_type == "Round":
                diameter = getattr(self, 'build_plate_diameter', 200)
                # Draw circular build plate
                theta = np.linspace(0, 2*np.pi, 50)
                x_circle = (diameter/2) * np.cos(theta)
                y_circle = (diameter/2) * np.sin(theta)
                z_circle = np.zeros_like(x_circle)
                self.model_ax.plot3D(x_circle, y_circle, z_circle, 'k-', linewidth=2, alpha=0.7)
            else:
                # Square/rectangular build plate
                x_size = getattr(self, 'build_plate_x', 220)
                y_size = getattr(self, 'build_plate_y', 210)

                # Draw rectangular outline
                x_corners = [-x_size/2, x_size/2, x_size/2, -x_size/2, -x_size/2]
                y_corners = [-y_size/2, -y_size/2, y_size/2, y_size/2, -y_size/2]
                z_corners = [0, 0, 0, 0, 0]

                self.model_ax.plot3D(x_corners, y_corners, z_corners, 'k-', linewidth=2, alpha=0.7)

        except Exception as e:
            print(f"Error adding build plate to matplotlib: {e}")

    def finish_load_model(self, file_path):
        """Finish loading model and update UI."""
        try:
            from pathlib import Path
            self.log_message(f"Model loaded: {Path(file_path).name}")
            self.status_label.setText(f"Model loaded: {Path(file_path).name}")

            # Update 3D axis limits if in 3D mode
            self.update_3d_axis_limits()

        except Exception as e:
            print(f"Error finishing model load: {e}")

    def start_slicing(self):
        """Start the slicing process."""
        if not self.mesh:
            QMessageBox.warning(self, "No Model", "Please load a 3D model first.")
            return

        self.log_message(f"Starting {self.current_mode} slicing...")
        self.slice_button.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.progress_bar.setRange(0, 0)  # Indeterminate progress
        self.status_label.setText(f"Slicing in {self.current_mode} mode...")

        # Store mesh bounds and layer height for accurate Z calculations
        self.mesh_bounds = self.mesh.bounds
        self.z_min = self.mesh_bounds[0][2]  # Minimum Z coordinate
        self.z_max = self.mesh_bounds[1][2]  # Maximum Z coordinate
        self.layer_height_value = self.layer_height.value()  # Store for Z calculations
        print(f"Mesh Z-range: {self.z_min:.3f} to {self.z_max:.3f}, layer height: {self.layer_height_value}")

        # Switch to Preview tab when slicing starts (like Orca behavior)
        if hasattr(self, 'viewer_tabs'):
            self.viewer_tabs.setCurrentIndex(1)  # Switch to Preview tab

        try:
            # Start slicing in a separate thread to prevent GUI freeze
            from PyQt6.QtCore import QThread, pyqtSignal

            class SlicingThread(QThread):
                finished = pyqtSignal()
                error = pyqtSignal(str)
                progress = pyqtSignal(str)
                layer_progress = pyqtSignal(int, object)  # layer_index, layer_data

                def __init__(self, parent, mesh, mode, config):
                    super().__init__()
                    self.parent = parent
                    self.mesh = mesh
                    self.mode = mode
                    self.config = config

                def run(self):
                    try:
                        self.progress.emit("Initializing slicing engine...")

                        # Create slicer core
                        if self.parent.slicer_core:
                            # Update configuration
                            self.config.layer_height = self.parent.layer_height.value()
                            self.config.slicing_mode = self.mode
                            self.config.print_speed = self.parent.print_speed.value()
                            self.config.infill_density = self.parent.infill_density.value() / 100.0

                            # Set non-planar mode - only use non-planar if explicitly requested AND compatible with slicing mode
                            nonplanar_text = self.parent.nonplanar_mode.currentText()
                            if "3-Axis Non-planar" in nonplanar_text and self.mode == "3axis":
                                self.config.nonplanar_mode = "3axis_nonplanar"
                            elif "5-Axis Non-planar" in nonplanar_text and self.mode == "5axis":
                                self.config.nonplanar_mode = "5axis_nonplanar"
                            else:
                                # Default to planar (regular) mode - this generates proper toolpaths
                                self.config.nonplanar_mode = "planar"

                            self.progress.emit(f"Slicing with {self.mode} mode ({self.config.nonplanar_mode})...")

                            # Perform slicing
                            slicer = SlicerCore(self.config)
                            layers = slicer.slice_mesh(self.mesh)

                            # Store layers for preview - handle 5-axis chunks
                            self.parent.current_layers = self._process_slicer_output(layers)

                            self.progress.emit(f"Generated {len(self.parent.current_layers)} layers")

                            # Generate G-code
                            if self.parent.gcode_writer:
                                self.progress.emit("Generating G-code...")
                                gcode_writer = GCodeWriter(self.config)
                                output_file = f"output_{self.mode}.gcode"
                                gcode_writer.write_gcode(layers, output_file)
                                self.progress.emit(f"G-code saved to {output_file}")

                            self.finished.emit()
                        else:
                            self.error.emit("Slicing core not available")

                    except Exception as e:
                        self.error.emit(str(e))

                def _resolve_height_conflicts(self, layers):
                    """Fix layers at same height by adding small offsets (hull/roof conflict fix)."""
                    if not layers:
                        return layers

                    print("Resolving height conflicts...")

                    # Group layers by Z-height to find conflicts
                    height_groups = {}
                    for i, layer in enumerate(layers):
                        z_height = None

                        # Extract Z-height from layer data
                        if isinstance(layer, dict):
                            if 'z_height' in layer:
                                z_height = layer['z_height']
                            elif 'position' in layer and isinstance(layer['position'], (list, tuple)) and len(layer['position']) >= 3:
                                z_height = layer['position'][2]

                        if z_height is not None:
                            # Round to avoid floating point precision issues
                            height_key = round(z_height, 6)
                            if height_key not in height_groups:
                                height_groups[height_key] = []
                            height_groups[height_key].append((i, layer, z_height))

                    # Find and fix conflicts
                    conflicts_found = 0
                    for height_key, layer_group in height_groups.items():
                        if len(layer_group) > 1:
                            conflicts_found += 1
                            print(f"Height conflict at Z={height_key:.3f}mm: {len(layer_group)} layers")

                            # Resolve by adding small offsets
                            for j, (layer_idx, layer, original_z) in enumerate(layer_group):
                                if j > 0:  # Keep first layer at original height
                                    offset = j * 0.001  # 1 micron offset per conflicting layer
                                    new_z = original_z + offset

                                    # Update layer data
                                    if isinstance(layer, dict):
                                        if 'z_height' in layer:
                                            layer['z_height'] = new_z
                                        if 'position' in layer and isinstance(layer['position'], (list, tuple)):
                                            pos = list(layer['position'])
                                            if len(pos) >= 3:
                                                pos[2] = new_z
                                                layer['position'] = pos

                                    print(f"  Offset layer {layer_idx}: {original_z:.3f} → {new_z:.6f}mm")

                    print(f"Resolved {conflicts_found} height conflicts")
                    return layers

                def _process_slicer_output(self, slicer_output):
                    """Process slicer output - handle both 3-axis layers and 5-axis chunks."""
                    if not slicer_output:
                        return []

                    # Check if this looks like 5-axis chunks (has chunk_index and layers)
                    if (isinstance(slicer_output, list) and len(slicer_output) > 0 and
                        isinstance(slicer_output[0], dict) and 'chunk_index' in slicer_output[0] and 'layers' in slicer_output[0]):

                        print("Processing 5-axis chunks for display...")
                        flattened_layers = []

                        for chunk in slicer_output:
                            chunk_layers = chunk.get('layers', [])
                            chunk_index = chunk.get('chunk_index', 0)

                            print(f"Chunk {chunk_index}: {len(chunk_layers)} layers")

                            # Add chunk layers to the flattened list
                            for i, layer in enumerate(chunk_layers):
                                # Add chunk info to layer for reference
                                if isinstance(layer, dict):
                                    layer['chunk_index'] = chunk_index
                                    layer['layer_in_chunk'] = i
                                flattened_layers.append(layer)

                                # Emit layer progress for animation if enabled
                                layer_idx = len(flattened_layers) - 1
                                self.layer_progress.emit(layer_idx, layer)

                        print(f"Flattened {len(flattened_layers)} total layers from {len(slicer_output)} chunks")

                        # Fix hull/roof height conflicts by adjusting duplicate Z heights
                        flattened_layers = self._resolve_height_conflicts(flattened_layers)

                        return flattened_layers

                    else:
                        # Regular 3-axis layers - emit progress for each layer
                        print(f"Processing {len(slicer_output)} regular layers")

                        for i, layer in enumerate(slicer_output):
                            # Emit layer progress for animation if enabled
                            self.layer_progress.emit(i, layer)

                        # Also resolve height conflicts for regular layers
                        processed_layers = self._resolve_height_conflicts(slicer_output)

                        return processed_layers

            # Create and start slicing thread
            self.slicing_thread = SlicingThread(self, self.mesh, self.current_mode, self.config)
            self.slicing_thread.finished.connect(self.finish_slicing)
            self.slicing_thread.error.connect(self.slicing_error)
            self.slicing_thread.progress.connect(self.log_message)
            self.slicing_thread.layer_progress.connect(self.handle_slicing_layer_progress)
            self.slicing_thread.start()

        except Exception as e:
            self.slicing_error(str(e))

    def handle_slicing_layer_progress(self, layer_index, layer_data):
        """Handle live layer progress during slicing for animation."""
        if self.enable_slicing_animation.isChecked() and hasattr(self, 'current_layers'):
            # Initialize current_layers list if not exists
            if not hasattr(self, 'current_layers') or self.current_layers is None:
                self.current_layers = []

            # Add the new layer to our list
            self.current_layers.append(layer_data)

            # Update the layer slider range
            if hasattr(self, 'layer_slider'):
                self.layer_slider.setRange(0, len(self.current_layers) - 1)
                self.layer_slider.setValue(layer_index)

            # Show the new layer in the preview
            self.update_gcode_preview(layer_index)

            # Add small delay for visual effect
            import time
            time.sleep(0.05)  # 50ms delay

    def finish_slicing(self):
        """Finish the slicing process."""
        self.slice_button.setEnabled(True)
        self.progress_bar.setVisible(False)
        self.log_message("Slicing completed successfully!")
        self.status_label.setText("Slicing complete - Ready for next operation")

        # Update layer slider range if layers were generated
        if hasattr(self, 'current_layers') and self.current_layers:
            max_layer = len(self.current_layers) - 1
            if hasattr(self, 'layer_slider'):
                self.layer_slider.setRange(0, max_layer)
                self.layer_slider.setValue(0)
                self.layer_label.setText(f"0 / {max_layer}")

            self.log_message(f"Generated {len(self.current_layers)} layers - Use Preview tab to examine")

    def slicing_error(self, error_msg):
        """Handle slicing errors."""
        self.slice_button.setEnabled(True)
        self.progress_bar.setVisible(False)
        self.log_message(f"Slicing error: {error_msg}")
        self.status_label.setText("Slicing failed")
        QMessageBox.critical(self, "Slicing Error", f"Slicing failed:\n{error_msg}")

    def log_message(self, message):
        """Add message to log."""
        from datetime import datetime
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_text.append(f"[{timestamp}] {message}")

    def show_about(self):
        """Show about dialog."""
        QMessageBox.about(self, "About",
                         "Advanced 5-Axis Python Slicer\n\n"
                         "Professional 5-axis FDM slicer with\n"
                         "non-planar capabilities and multi-directional slicing.\n\n"
                         "Version 1.0")

    def load_settings(self):
        """Load user settings."""
        try:
            self.layer_height.setValue(self.settings.value("layer_height", 0.2, float))
            self.line_width.setValue(self.settings.value("line_width", 0.4, float))
            self.print_speed.setValue(self.settings.value("print_speed", 60, int))
            self.infill_density.setValue(self.settings.value("infill_density", 20, int))
        except Exception as e:
            print(f"Settings load error: {e}")

    def save_settings(self):
        """Save user settings."""
        try:
            self.settings.setValue("layer_height", self.layer_height.value())
            self.settings.setValue("line_width", self.line_width.value())
            self.settings.setValue("print_speed", self.print_speed.value())
            self.settings.setValue("infill_density", self.infill_density.value())
        except Exception as e:
            print(f"Settings save error: {e}")

    def closeEvent(self, event):
        """Handle application close."""
        self.save_settings()
        event.accept()


def main():
    """Main function to run the clean GUI."""
    app = QApplication(sys.argv)
    app.setApplicationName("5-Axis Slicer")
    app.setOrganizationName("5AxisSlicer")

    window = Clean5AxisSlicerGUI()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()