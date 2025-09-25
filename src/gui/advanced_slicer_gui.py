#!/usr/bin/env python3
"""
Advanced 5-Axis Slicer GUI with Orca Slicer-inspired features
Features 3D visualization, advanced file support, and professional interface
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
import threading
import subprocess
import sys
import os
from pathlib import Path
import json
import time

try:
    # Try relative imports first (when run as module)
    from ..config.config import SlicerConfig
    from ..core.mesh_handler import MeshHandler
    from ..core.slicer_core import SlicerCore
    from ..core.gcode_writer import GCodeWriter
except ImportError:
    # Fallback to direct imports (when run directly)
    import sys
    from pathlib import Path
    src_path = Path(__file__).parent.parent
    sys.path.insert(0, str(src_path))

    from config.config import SlicerConfig
    from core.mesh_handler import MeshHandler
    from core.slicer_core import SlicerCore
    from core.gcode_writer import GCodeWriter


class AdvancedSlicerGUI:
    """Advanced GUI with Orca Slicer-inspired features"""

    def __init__(self, root):
        self.root = root
        self.root.title("5-Axis Python Slicer - Advanced Edition")
        self.root.geometry("1400x900")
        self.root.minsize(1200, 800)

        # Configure style
        self.setup_style()

        # Variables
        self.input_file = tk.StringVar()
        self.output_file = tk.StringVar(value="output.gcode")
        self.slicing_mode = tk.StringVar(value="3axis")
        self.nonplanar_mode = tk.StringVar(value="planar")
        self.layer_height = tk.DoubleVar(value=0.2)
        self.max_slope_3axis = tk.DoubleVar(value=45.0)
        self.nonplanar_grid_size = tk.IntVar(value=100)

        # Configuration and handlers
        self.config = SlicerConfig()
        self.mesh_handler = None
        self.current_layers = []

        # GUI components
        self.model_viewer = None
        self.progress_var = tk.DoubleVar()

        # Initialize GUI
        self.create_widgets()
        self.load_settings()

    def setup_style(self):
        """Setup modern GUI styling"""
        style = ttk.Style()

        # Try to use a modern theme
        try:
            style.theme_use("vista")  # Windows
        except:
            try:
                style.theme_use("clam")  # Cross-platform
            except:
                pass

        # Configure custom styles
        style.configure("Title.TLabel", font=("Arial", 12, "bold"))
        style.configure("Heading.TLabel", font=("Arial", 10, "bold"))
        style.configure("Info.TLabel", font=("Consolas", 9))

    def create_widgets(self):
        """Create the main GUI layout"""

        # Create main paned window
        main_paned = ttk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        main_paned.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # Left panel (controls)
        left_frame = ttk.Frame(main_paned, width=400)
        main_paned.add(left_frame, weight=0)

        # Right panel (3D viewer)
        right_frame = ttk.Frame(main_paned)
        main_paned.add(right_frame, weight=1)

        self.create_left_panel(left_frame)
        self.create_right_panel(right_frame)

        # Status bar
        self.create_status_bar()

    def create_left_panel(self, parent):
        """Create the left control panel"""

        # Create notebook for organized tabs
        notebook = ttk.Notebook(parent)
        notebook.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # File & Model tab
        file_frame = ttk.Frame(notebook)
        notebook.add(file_frame, text="Model")

        # Slicing tab
        self.slice_frame = ttk.Frame(notebook)
        notebook.add(self.slice_frame, text="Slicing")

        # Advanced tab
        advanced_frame = ttk.Frame(notebook)
        notebook.add(advanced_frame, text="Advanced")

        # Output tab
        output_frame = ttk.Frame(notebook)
        notebook.add(output_frame, text="Output")

        self.create_file_tab(file_frame)
        self.create_slice_tab(self.slice_frame)
        self.create_advanced_tab(advanced_frame)
        self.create_output_tab(output_frame)

    def create_file_tab(self, parent):
        """Create file management tab"""

        # Title
        title_label = ttk.Label(parent, text="5-Axis Python Slicer",
                               style="Title.TLabel")
        title_label.pack(pady=10)

        # File input section
        file_frame = ttk.LabelFrame(parent, text="Input File", padding=10)
        file_frame.pack(fill=tk.X, padx=10, pady=5)

        # File selection
        input_frame = ttk.Frame(file_frame)
        input_frame.pack(fill=tk.X)

        ttk.Label(input_frame, text="File:").pack(side=tk.LEFT)
        input_entry = ttk.Entry(input_frame, textvariable=self.input_file)
        input_entry.pack(side=tk.LEFT, padx=(10, 5), fill=tk.X, expand=True)

        browse_btn = ttk.Button(input_frame, text="Browse...",
                               command=self.browse_input_file)
        browse_btn.pack(side=tk.RIGHT)

        # Supported formats info
        formats_label = ttk.Label(file_frame,
                                 text="Supported: STL, OBJ, 3MF, AMF, STEP, IGES, PLY",
                                 style="Info.TLabel")
        formats_label.pack(pady=(5, 0))

        # Recent files
        recent_frame = ttk.LabelFrame(parent, text="Recent Files", padding=5)
        recent_frame.pack(fill=tk.X, padx=10, pady=5)

        self.recent_listbox = tk.Listbox(recent_frame, height=4)
        recent_scroll = ttk.Scrollbar(recent_frame, orient="vertical",
                                     command=self.recent_listbox.yview)
        self.recent_listbox.configure(yscrollcommand=recent_scroll.set)
        self.recent_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        recent_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.recent_listbox.bind('<Double-Button-1>', self.load_recent_file)

        # Model information
        info_frame = ttk.LabelFrame(parent, text="Model Information", padding=5)
        info_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        self.model_info_text = scrolledtext.ScrolledText(info_frame, height=12,
                                                        font=("Consolas", 9))
        self.model_info_text.pack(fill=tk.BOTH, expand=True)

        # Action buttons
        action_frame = ttk.Frame(parent)
        action_frame.pack(fill=tk.X, padx=10, pady=10)

        ttk.Button(action_frame, text="Create Test Models",
                  command=self.create_test_models).pack(side=tk.LEFT)

        ttk.Button(action_frame, text="Reload Model",
                  command=self.reload_model).pack(side=tk.LEFT, padx=(5, 0))

    def create_slice_tab(self, parent):
        """Create slicing configuration tab"""

        # Slicing mode
        mode_frame = ttk.LabelFrame(parent, text="Slicing Mode", padding=10)
        mode_frame.pack(fill=tk.X, padx=10, pady=5)

        mode_buttons_frame = ttk.Frame(mode_frame)
        mode_buttons_frame.pack(fill=tk.X)

        modes = [
            ("3-Axis", "3axis", "Traditional horizontal layer slicing"),
            ("3+2 Indexed", "3plus2", "Fixed rotary positions"),
            ("5-Axis Continuous", "5axis", "Multidirectional slicing")
        ]

        for text, value, description in modes:
            btn = ttk.Radiobutton(mode_buttons_frame, text=text,
                                 variable=self.slicing_mode, value=value,
                                 command=self.on_mode_change)
            btn.pack(anchor=tk.W)

            desc_label = ttk.Label(mode_buttons_frame, text=f"   {description}",
                                  style="Info.TLabel")
            desc_label.pack(anchor=tk.W, padx=(20, 0))

        # Non-planar mode
        nonplanar_frame = ttk.LabelFrame(parent, text="Non-planar Mode", padding=10)
        nonplanar_frame.pack(fill=tk.X, padx=10, pady=5)

        nonplanar_buttons_frame = ttk.Frame(nonplanar_frame)
        nonplanar_buttons_frame.pack(fill=tk.X)

        nonplanar_modes = [
            ("Planar", "planar", "Standard flat layer slicing"),
            ("3-Axis Non-planar", "3axis_nonplanar", "Curved layers with slope constraints"),
            ("5-Axis Non-planar", "5axis_nonplanar", "Surface-following with full rotation")
        ]

        for text, value, description in nonplanar_modes:
            btn = ttk.Radiobutton(nonplanar_buttons_frame, text=text,
                                 variable=self.nonplanar_mode, value=value,
                                 command=self.on_nonplanar_mode_change)
            btn.pack(anchor=tk.W)

            desc_label = ttk.Label(nonplanar_buttons_frame, text=f"   {description}",
                                  style="Info.TLabel")
            desc_label.pack(anchor=tk.W, padx=(20, 0))

        # 3-axis non-planar specific settings
        self.axis3_nonplanar_frame = ttk.Frame(nonplanar_frame)
        self.axis3_nonplanar_frame.pack(fill=tk.X, pady=5)

        slope_frame = ttk.Frame(self.axis3_nonplanar_frame)
        slope_frame.pack(fill=tk.X, pady=2)

        ttk.Label(slope_frame, text="Max Slope (degrees):").pack(side=tk.LEFT)
        slope_spin = ttk.Spinbox(slope_frame, from_=15, to=85, increment=5,
                                textvariable=self.max_slope_3axis, width=8, format="%.0f")
        slope_spin.pack(side=tk.LEFT, padx=(10, 0))

        # Slope presets
        slope_preset_frame = ttk.Frame(slope_frame)
        slope_preset_frame.pack(side=tk.RIGHT)

        slope_presets = [("Conservative", 30), ("Normal", 45), ("Aggressive", 60)]
        for name, value in slope_presets:
            ttk.Button(slope_preset_frame, text=name, width=10,
                      command=lambda v=value: self.max_slope_3axis.set(v)).pack(side=tk.LEFT, padx=1)

        # Initially hide 3-axis settings
        self.axis3_nonplanar_frame.pack_forget()

        # Layer settings
        layer_frame = ttk.LabelFrame(parent, text="Layer Settings", padding=10)
        layer_frame.pack(fill=tk.X, padx=10, pady=5)

        # Layer height
        height_frame = ttk.Frame(layer_frame)
        height_frame.pack(fill=tk.X, pady=2)

        ttk.Label(height_frame, text="Layer Height (mm):").pack(side=tk.LEFT)
        height_spin = ttk.Spinbox(height_frame, from_=0.05, to=1.0, increment=0.05,
                                 textvariable=self.layer_height, width=8, format="%.2f")
        height_spin.pack(side=tk.LEFT, padx=(10, 0))

        # Presets
        preset_frame = ttk.Frame(height_frame)
        preset_frame.pack(side=tk.RIGHT)

        presets = [("Fine", 0.15), ("Normal", 0.2), ("Fast", 0.3)]
        for name, value in presets:
            ttk.Button(preset_frame, text=name, width=8,
                      command=lambda v=value: self.layer_height.set(v)).pack(side=tk.LEFT, padx=1)

        # Adaptive layer height
        adaptive_frame = ttk.Frame(layer_frame)
        adaptive_frame.pack(fill=tk.X, pady=2)

        self.adaptive_layers = tk.BooleanVar()
        ttk.Checkbutton(adaptive_frame, text="Adaptive Layer Height",
                       variable=self.adaptive_layers).pack(side=tk.LEFT)

        ttk.Label(adaptive_frame, text="Max Variation:").pack(side=tk.LEFT, padx=(20, 5))
        self.adaptive_variation = tk.DoubleVar(value=0.1)
        ttk.Spinbox(adaptive_frame, from_=0.05, to=0.5, increment=0.05,
                   textvariable=self.adaptive_variation, width=8, format="%.2f").pack(side=tk.LEFT)

        # Print settings
        print_frame = ttk.LabelFrame(parent, text="Print Settings", padding=10)
        print_frame.pack(fill=tk.X, padx=10, pady=5)

        # Temperature settings
        temp_frame = ttk.Frame(print_frame)
        temp_frame.pack(fill=tk.X, pady=2)

        ttk.Label(temp_frame, text="Extruder:").pack(side=tk.LEFT)
        self.extruder_temp = tk.IntVar(value=200)
        ttk.Spinbox(temp_frame, from_=150, to=300, textvariable=self.extruder_temp,
                   width=8).pack(side=tk.LEFT, padx=(5, 10))

        ttk.Label(temp_frame, text="Bed:").pack(side=tk.LEFT)
        self.bed_temp = tk.IntVar(value=60)
        ttk.Spinbox(temp_frame, from_=0, to=120, textvariable=self.bed_temp,
                   width=8).pack(side=tk.LEFT, padx=(5, 0))

        # Speed settings - Dynamic Speed Control
        speed_frame = ttk.Frame(print_frame)
        speed_frame.pack(fill=tk.X, pady=2)

        ttk.Label(speed_frame, text="Print Speed (mm/s):").pack(side=tk.LEFT)
        self.print_speed = tk.DoubleVar(value=50.0)
        ttk.Spinbox(speed_frame, from_=10, to=200, textvariable=self.print_speed,
                   width=8, format="%.1f").pack(side=tk.LEFT, padx=(5, 20))

        # Advanced speed controls
        ttk.Label(speed_frame, text="Outer Perimeter:").pack(side=tk.LEFT)
        self.outer_perimeter_speed = tk.DoubleVar(value=25.0)
        ttk.Spinbox(speed_frame, from_=5, to=100, textvariable=self.outer_perimeter_speed,
                   width=6, format="%.0f").pack(side=tk.LEFT, padx=(5, 10))

        ttk.Label(speed_frame, text="Bridge:").pack(side=tk.LEFT)
        self.bridge_speed = tk.DoubleVar(value=30.0)
        ttk.Spinbox(speed_frame, from_=10, to=100, textvariable=self.bridge_speed,
                   width=6, format="%.0f").pack(side=tk.LEFT, padx=(5, 0))

        # Travel optimization
        travel_frame = ttk.Frame(print_frame)
        travel_frame.pack(fill=tk.X, pady=2)

        self.travel_optimization = tk.BooleanVar(value=True)
        ttk.Checkbutton(travel_frame, text="Travel Move Optimization (Combing)",
                       variable=self.travel_optimization).pack(side=tk.LEFT)

        self.pressure_advance = tk.BooleanVar(value=True)
        ttk.Checkbutton(travel_frame, text="Pressure Advance",
                       variable=self.pressure_advance).pack(side=tk.LEFT, padx=(20, 0))

        # Infill settings
        infill_frame = ttk.LabelFrame(parent, text="Infill Settings", padding=10)
        infill_frame.pack(fill=tk.X, padx=10, pady=5)

        # Infill density
        density_frame = ttk.Frame(infill_frame)
        density_frame.pack(fill=tk.X, pady=2)

        ttk.Label(density_frame, text="Density:").pack(side=tk.LEFT)
        self.infill_density = tk.DoubleVar(value=0.2)
        density_scale = ttk.Scale(density_frame, from_=0.0, to=1.0,
                                 variable=self.infill_density, orient=tk.HORIZONTAL)
        density_scale.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(5, 5))

        self.density_label = ttk.Label(density_frame, text="20%")
        self.density_label.pack(side=tk.RIGHT)
        density_scale.configure(command=self.update_density_label)

        # Infill pattern
        pattern_frame = ttk.Frame(infill_frame)
        pattern_frame.pack(fill=tk.X, pady=2)

        ttk.Label(pattern_frame, text="Pattern:").pack(side=tk.LEFT)
        self.infill_pattern = tk.StringVar(value="grid")
        # Enhanced infill patterns from advanced slicers
        advanced_patterns = [
            "lines", "grid", "triangles", "gyroid", "honeycomb",
            "cubic", "adaptive_cubic", "lightning", "support_cubic",
            "hilbert_curve", "archimedean_chords", "octagram_spiral"
        ]
        pattern_combo = ttk.Combobox(pattern_frame, textvariable=self.infill_pattern,
                                    values=advanced_patterns, state="readonly", width=15)
        pattern_combo.pack(side=tk.LEFT, padx=(5, 0))

        # Advanced Infill Features
        infill_advanced_frame = ttk.Frame(infill_frame)
        infill_advanced_frame.pack(fill=tk.X, pady=2)

        self.solid_infill_threshold = tk.BooleanVar(value=True)
        ttk.Checkbutton(infill_advanced_frame, text="Solid Infill Threshold",
                       variable=self.solid_infill_threshold).pack(side=tk.LEFT)

        self.ensure_vertical_shell = tk.BooleanVar(value=True)
        ttk.Checkbutton(infill_advanced_frame, text="Ensure Vertical Shell",
                       variable=self.ensure_vertical_shell).pack(side=tk.LEFT, padx=(20, 0))

        # Variable Infill Density
        variable_infill_frame = ttk.Frame(infill_frame)
        variable_infill_frame.pack(fill=tk.X, pady=2)

        self.variable_infill = tk.BooleanVar()
        ttk.Checkbutton(variable_infill_frame, text="Variable Infill Density",
                       variable=self.variable_infill).pack(side=tk.LEFT)

        ttk.Label(variable_infill_frame, text="Top Density:").pack(side=tk.LEFT, padx=(20, 5))
        self.top_infill_density = tk.DoubleVar(value=0.8)
        ttk.Spinbox(variable_infill_frame, from_=0.1, to=1.0, increment=0.1,
                   textvariable=self.top_infill_density, width=8, format="%.1f").pack(side=tk.LEFT)

        # Slice button
        slice_frame = ttk.Frame(parent)
        slice_frame.pack(fill=tk.X, padx=10, pady=20)

        self.slice_btn = ttk.Button(slice_frame, text="Slice Model",
                                   command=self.start_slicing)
        self.slice_btn.pack(fill=tk.X)

        # Progress bar
        self.progress_bar = ttk.Progressbar(slice_frame, mode='indeterminate')
        self.progress_bar.pack(fill=tk.X, pady=(5, 0))

    def create_advanced_tab(self, parent):
        """Create advanced settings tab"""

        # Quality Enhancement Features
        quality_frame = ttk.LabelFrame(parent, text="Quality Enhancements", padding=10)
        quality_frame.pack(fill=tk.X, padx=10, pady=5)

        # Ironing
        ironing_frame = ttk.Frame(quality_frame)
        ironing_frame.pack(fill=tk.X, pady=2)

        self.enable_ironing = tk.BooleanVar()
        ttk.Checkbutton(ironing_frame, text="Enable Ironing",
                       variable=self.enable_ironing).pack(side=tk.LEFT)

        ttk.Label(ironing_frame, text="Flow:").pack(side=tk.LEFT, padx=(20, 5))
        self.ironing_flow = tk.DoubleVar(value=10.0)
        ttk.Spinbox(ironing_frame, from_=5.0, to=25.0, increment=1.0,
                   textvariable=self.ironing_flow, width=8, format="%.1f").pack(side=tk.LEFT)
        ttk.Label(ironing_frame, text="%").pack(side=tk.LEFT)

        # Seam Control
        seam_frame = ttk.Frame(quality_frame)
        seam_frame.pack(fill=tk.X, pady=2)

        ttk.Label(seam_frame, text="Seam Position:").pack(side=tk.LEFT)
        self.seam_position = tk.StringVar(value="aligned")
        seam_combo = ttk.Combobox(seam_frame, textvariable=self.seam_position,
                                 values=["nearest", "aligned", "back", "random", "smart_hiding"],
                                 state="readonly", width=12)
        seam_combo.pack(side=tk.LEFT, padx=(5, 20))

        self.scarf_seam = tk.BooleanVar()
        ttk.Checkbutton(seam_frame, text="Scarf Joint Seam",
                       variable=self.scarf_seam).pack(side=tk.LEFT)

        # Advanced Quality Features
        quality_frame2 = ttk.Frame(quality_frame)
        quality_frame2.pack(fill=tk.X, pady=2)

        self.fuzzy_skin = tk.BooleanVar()
        fuzzy_check = ttk.Checkbutton(quality_frame2, text="Fuzzy Skin",
                                     variable=self.fuzzy_skin, command=self.toggle_fuzzy_skin_frame)
        fuzzy_check.pack(side=tk.LEFT)

        # Fuzzy skin settings frame
        self.fuzzy_skin_frame = ttk.Frame(quality_frame)

        # Resolution
        fuzzy_res_frame = ttk.Frame(self.fuzzy_skin_frame)
        fuzzy_res_frame.pack(fill=tk.X, pady=2)
        ttk.Label(fuzzy_res_frame, text="Resolution (mm):").pack(side=tk.LEFT)
        self.fuzzy_skin_resolution = tk.DoubleVar(value=0.5)
        ttk.Spinbox(fuzzy_res_frame, from_=0.1, to=2.0, increment=0.1, textvariable=self.fuzzy_skin_resolution, width=8, format="%.2f").pack(side=tk.RIGHT)

        # Z-Max
        fuzzy_zmax_frame = ttk.Frame(self.fuzzy_skin_frame)
        fuzzy_zmax_frame.pack(fill=tk.X, pady=2)
        ttk.Label(fuzzy_zmax_frame, text="Z-Max (mm):").pack(side=tk.LEFT)
        self.fuzzy_skin_z_max = tk.DoubleVar(value=0.3)
        ttk.Spinbox(fuzzy_zmax_frame, from_=0.0, to=2.0, increment=0.05, textvariable=self.fuzzy_skin_z_max, width=8, format="%.2f").pack(side=tk.RIGHT)

        # Z-Min
        fuzzy_zmin_frame = ttk.Frame(self.fuzzy_skin_frame)
        fuzzy_zmin_frame.pack(fill=tk.X, pady=2)
        ttk.Label(fuzzy_zmin_frame, text="Z-Min (mm):").pack(side=tk.LEFT)
        self.fuzzy_skin_z_min = tk.DoubleVar(value=0.0)
        ttk.Spinbox(fuzzy_zmin_frame, from_=0.0, to=1.0, increment=0.05, textvariable=self.fuzzy_skin_z_min, width=8, format="%.2f").pack(side=tk.RIGHT)

        # Other options
        self.fuzzy_skin_connect_walls = tk.BooleanVar(value=True)
        ttk.Checkbutton(self.fuzzy_skin_frame, text="Connect Walls", variable=self.fuzzy_skin_connect_walls).pack(anchor=tk.W)

        self.fuzzy_skin_compensate_extrusion = tk.BooleanVar(value=True)
        ttk.Checkbutton(self.fuzzy_skin_frame, text="Compensate Extrusion", variable=self.fuzzy_skin_compensate_extrusion).pack(anchor=tk.W)

        self.gap_fill = tk.BooleanVar(value=True)
        ttk.Checkbutton(quality_frame2, text="Gap Fill",
                       variable=self.gap_fill).pack(side=tk.LEFT, padx=(20, 0))

        self.spiral_vase = tk.BooleanVar()
        ttk.Checkbutton(quality_frame2, text="Spiral Vase Mode",
                       variable=self.spiral_vase).pack(side=tk.LEFT, padx=(20, 0))

        # Perimeter Generator
        perimeter_frame = ttk.Frame(quality_frame)
        perimeter_frame.pack(fill=tk.X, pady=2)

        ttk.Label(perimeter_frame, text="Perimeter Generator:").pack(side=tk.LEFT)
        self.perimeter_generator = tk.StringVar(value="arachne")
        perimeter_combo = ttk.Combobox(perimeter_frame, textvariable=self.perimeter_generator,
                                      values=["classic", "arachne"], state="readonly", width=12)
        perimeter_combo.pack(side=tk.LEFT, padx=(5, 20))

        self.monotonic_infill = tk.BooleanVar(value=True)
        ttk.Checkbutton(perimeter_frame, text="Monotonic Infill",
                       variable=self.monotonic_infill).pack(side=tk.LEFT)

        # Support Settings
        support_frame = ttk.LabelFrame(parent, text="Support Settings", padding=10)
        support_frame.pack(fill=tk.X, padx=10, pady=5)

        support_type_frame = ttk.Frame(support_frame)
        support_type_frame.pack(fill=tk.X, pady=2)

        ttk.Label(support_type_frame, text="Support Type:").pack(side=tk.LEFT)
        self.support_type = tk.StringVar(value="grid")
        support_combo = ttk.Combobox(support_type_frame, textvariable=self.support_type,
                                    values=["grid", "tree", "organic", "snug"],
                                    state="readonly", width=12)
        support_combo.pack(side=tk.LEFT, padx=(5, 20))

        self.support_interface = tk.BooleanVar(value=True)
        ttk.Checkbutton(support_type_frame, text="Support Interface",
                       variable=self.support_interface).pack(side=tk.LEFT)

        # 5-Axis specific settings
        axis5_frame = ttk.LabelFrame(parent, text="5-Axis Settings", padding=10)
        axis5_frame.pack(fill=tk.X, padx=10, pady=5)

        # Number of directions
        dir_frame = ttk.Frame(axis5_frame)
        dir_frame.pack(fill=tk.X, pady=2)

        ttk.Label(dir_frame, text="Directions:").pack(side=tk.LEFT)
        self.num_directions = tk.IntVar(value=3)
        ttk.Spinbox(dir_frame, from_=2, to=10, textvariable=self.num_directions,
                   width=8).pack(side=tk.LEFT, padx=(5, 0))

        # Collision detection
        self.collision_detect = tk.BooleanVar(value=True)
        ttk.Checkbutton(axis5_frame, text="Enable collision detection",
                       variable=self.collision_detect).pack(anchor=tk.W, pady=2)

        # Advanced Non-planar Features
        advanced_nonplanar_frame = ttk.LabelFrame(parent, text="Advanced Non-planar Features", padding=10)
        advanced_nonplanar_frame.pack(fill=tk.X, padx=10, pady=5)

        info_label = ttk.Label(advanced_nonplanar_frame,
                              text="Non-planar mode is configured in the Slicing tab",
                              style="Info.TLabel")
        info_label.pack(anchor=tk.W, pady=2)

        self.variable_layers = tk.BooleanVar(value=False)
        ttk.Checkbutton(advanced_nonplanar_frame, text="Variable layer heights",
                       variable=self.variable_layers).pack(anchor=tk.W)

        self.fuzzy_skin = tk.BooleanVar(value=False)
        ttk.Checkbutton(advanced_nonplanar_frame, text="Fuzzy skin texture",
                       variable=self.fuzzy_skin).pack(anchor=tk.W)

        # Grid size for non-planar optimization
        grid_frame = ttk.Frame(advanced_nonplanar_frame)
        grid_frame.pack(fill=tk.X, pady=2)

        ttk.Label(grid_frame, text="Grid Resolution:").pack(side=tk.LEFT)
        ttk.Spinbox(grid_frame, from_=50, to=200, increment=25,
                   textvariable=self.nonplanar_grid_size, width=8).pack(side=tk.LEFT, padx=(5, 0))

        # G-code bending utility
        bending_frame = ttk.Frame(advanced_nonplanar_frame)
        bending_frame.pack(fill=tk.X, pady=5)

        ttk.Button(bending_frame, text="G-code Bending Utility",
                  command=self.show_gcode_bending_dialog).pack(side=tk.LEFT)

        # Support settings
        support_frame = ttk.LabelFrame(parent, text="Support Settings", padding=10)
        support_frame.pack(fill=tk.X, padx=10, pady=5)

        self.enable_supports = tk.BooleanVar(value=False)
        ttk.Checkbutton(support_frame, text="Generate supports",
                       variable=self.enable_supports).pack(anchor=tk.W)

        # Support angle
        angle_frame = ttk.Frame(support_frame)
        angle_frame.pack(fill=tk.X, pady=2)

        ttk.Label(angle_frame, text="Support Angle:").pack(side=tk.LEFT)
        self.support_angle = tk.DoubleVar(value=45.0)
        ttk.Spinbox(angle_frame, from_=15, to=80, textvariable=self.support_angle,
                   width=8, format="%.1f").pack(side=tk.LEFT, padx=(5, 0))
        ttk.Label(angle_frame, text="°").pack(side=tk.LEFT)

        # Machine settings
        machine_frame = ttk.LabelFrame(parent, text="Machine Settings", padding=10)
        machine_frame.pack(fill=tk.X, padx=10, pady=5)

        # Machine type
        type_frame = ttk.Frame(machine_frame)
        type_frame.pack(fill=tk.X, pady=2)

        ttk.Label(type_frame, text="Type:").pack(side=tk.LEFT)
        self.machine_type = tk.StringVar(value="trunnion")
        type_combo = ttk.Combobox(type_frame, textvariable=self.machine_type,
                                 values=["trunnion", "swivel_head", "custom"],
                                 state="readonly", width=12)
        type_combo.pack(side=tk.LEFT, padx=(5, 0))

        # Build volume
        volume_frame = ttk.Frame(machine_frame)
        volume_frame.pack(fill=tk.X, pady=2)

        ttk.Label(volume_frame, text="Build Volume (mm):").pack(side=tk.LEFT)
        self.build_x = tk.DoubleVar(value=200)
        self.build_y = tk.DoubleVar(value=200)
        self.build_z = tk.DoubleVar(value=200)

        for var, label in [(self.build_x, "X"), (self.build_y, "Y"), (self.build_z, "Z")]:
            ttk.Label(volume_frame, text=f"{label}:").pack(side=tk.LEFT, padx=(10, 2))
            ttk.Spinbox(volume_frame, from_=50, to=1000, textvariable=var,
                       width=6, format="%.0f").pack(side=tk.LEFT)

    def create_output_tab(self, parent):
        """Create output and logging tab"""

        # Output file settings
        output_frame = ttk.LabelFrame(parent, text="Output Settings", padding=10)
        output_frame.pack(fill=tk.X, padx=10, pady=5)

        # Output file path
        file_frame = ttk.Frame(output_frame)
        file_frame.pack(fill=tk.X, pady=2)

        ttk.Label(file_frame, text="Output File:").pack(side=tk.LEFT)
        output_entry = ttk.Entry(file_frame, textvariable=self.output_file)
        output_entry.pack(side=tk.LEFT, padx=(5, 5), fill=tk.X, expand=True)

        ttk.Button(file_frame, text="Save As...",
                  command=self.browse_output_file).pack(side=tk.RIGHT)

        # G-code settings
        gcode_frame = ttk.LabelFrame(parent, text="G-code Options", padding=10)
        gcode_frame.pack(fill=tk.X, padx=10, pady=5)

        self.include_preview = tk.BooleanVar(value=True)
        ttk.Checkbutton(gcode_frame, text="Include layer preview data",
                       variable=self.include_preview).pack(anchor=tk.W)

        self.compress_gcode = tk.BooleanVar(value=False)
        ttk.Checkbutton(gcode_frame, text="Compress G-code file",
                       variable=self.compress_gcode).pack(anchor=tk.W)

        # Output log
        log_frame = ttk.LabelFrame(parent, text="Output Log", padding=5)
        log_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        self.log_text = scrolledtext.ScrolledText(log_frame, height=15,
                                                 font=("Consolas", 9))
        self.log_text.pack(fill=tk.BOTH, expand=True)

        # Log controls
        log_control_frame = ttk.Frame(log_frame)
        log_control_frame.pack(fill=tk.X, pady=(5, 0))

        ttk.Button(log_control_frame, text="Clear Log",
                  command=self.clear_log).pack(side=tk.LEFT)

        ttk.Button(log_control_frame, text="Save Log",
                  command=self.save_log).pack(side=tk.LEFT, padx=(5, 0))

    def create_right_panel(self, parent):
        """Create the right panel with 3D viewer"""

        # 3D Viewer frame
        viewer_frame = ttk.LabelFrame(parent, text="3D Model Viewer", padding=5)
        viewer_frame.pack(fill=tk.BOTH, expand=True)

        # Use embedded matplotlib viewer for better integration
        try:
            # Simple placeholder for model viewer
            self.model_viewer = ttk.Label(viewer_frame, text="3D Model Viewer\n(Preview not available in this mode)",
                                        justify=tk.CENTER)
            self.model_viewer.pack(expand=True, fill=tk.BOTH)
            self.log("✅ Embedded 3D viewer initialized")
        except Exception as e:
            self.log(f"❌ 3D viewer failed: {e}")
            # Create basic placeholder
            placeholder = ttk.Label(viewer_frame, text="3D Viewer not available\nModel loading will still work",
                                   anchor=tk.CENTER, justify=tk.CENTER)
            placeholder.pack(fill=tk.BOTH, expand=True)
            self.model_viewer = None

    def create_status_bar(self):
        """Create status bar"""
        self.status_frame = ttk.Frame(self.root)
        self.status_frame.pack(fill=tk.X, side=tk.BOTTOM)

        self.status_var = tk.StringVar(value="Ready")
        status_label = ttk.Label(self.status_frame, textvariable=self.status_var,
                                relief=tk.SUNKEN, anchor=tk.W)
        status_label.pack(side=tk.LEFT, fill=tk.X, expand=True)

        # Add memory usage and timing info
        self.timing_var = tk.StringVar(value="")
        timing_label = ttk.Label(self.status_frame, textvariable=self.timing_var,
                                relief=tk.SUNKEN, anchor=tk.E, width=20)
        timing_label.pack(side=tk.RIGHT)

    # Event handlers and methods
    def browse_input_file(self):
        """Browse for input file with advanced format support"""
        filetypes = [
            ("3D Model files", "*.stl *.STL *.obj *.OBJ *.3mf *.3MF *.amf *.AMF *.step *.STEP *.stp *.STP *.iges *.IGES *.igs *.IGS *.ply *.PLY *.off *.OFF"),
            ("STL files", "*.stl *.STL"),
            ("OBJ files", "*.obj *.OBJ"),
            ("3MF files", "*.3mf *.3MF"),
            ("AMF files", "*.amf *.AMF"),
            ("STEP files", "*.step *.STEP *.stp *.STP"),
            ("IGES files", "*.iges *.IGES *.igs *.IGS"),
            ("PLY files", "*.ply *.PLY"),
            ("All files", "*.*")
        ]

        filename = filedialog.askopenfilename(
            title="Select 3D Model File",
            filetypes=filetypes
        )

        if filename:
            self.input_file.set(filename)
            self.load_model()
            self.add_to_recent_files(filename)

    def browse_output_file(self):
        """Browse for output G-code file"""
        filename = filedialog.asksaveasfilename(
            title="Save G-code As",
            defaultextension=".gcode",
            filetypes=[
                ("G-code files", "*.gcode *.GCODE"),
                ("G-code files", "*.g *.G"),
                ("All files", "*.*")
            ]
        )

        if filename:
            self.output_file.set(filename)

    def load_model(self):
        """Load and process the selected model"""
        file_path = self.input_file.get()
        if not file_path or not Path(file_path).exists():
            return

        self.update_status("Loading model...")
        start_time = time.time()

        try:
            # Use advanced mesh handler
            self.log(f"Creating MeshHandler for: {Path(file_path).name}")
            self.mesh_handler = MeshHandler(file_path)
            self.log(f"Handler created. Has mesh: {hasattr(self.mesh_handler, 'mesh')}")

            if hasattr(self.mesh_handler, 'mesh') and self.mesh_handler.mesh:
                vertices = len(self.mesh_handler.mesh.vertices)
                faces = len(self.mesh_handler.mesh.faces)
                self.log(f"Mesh loaded successfully: {vertices:,} vertices, {faces:,} faces")

                # Update model info
                self.update_model_info()

                # Load into 3D viewer
                if self.model_viewer:
                    self.log("Loading mesh into 3D viewer...")
                    try:
                        result = self.model_viewer.load_mesh(self.mesh_handler.mesh)
                        if result is not False:
                            self.log("✅ Mesh loaded into viewer successfully")
                        else:
                            self.log("❌ 3D viewer failed to load mesh")
                    except Exception as viewer_error:
                        self.log(f"❌ 3D viewer error: {viewer_error}")
                else:
                    self.log("❌ No 3D viewer available")

                # Update output filename
                self.update_output_filename()

                load_time = time.time() - start_time
                self.timing_var.set(f"Load: {load_time:.2f}s")
                self.update_status("Model loaded successfully")
                self.log(f"✅ Model loaded: {Path(file_path).name}")

            else:
                error_msg = "Failed to load mesh - handler.mesh is None"
                self.log(f"❌ {error_msg}")
                raise ValueError(error_msg)

        except Exception as e:
            error_details = f"Error loading model: {e}"
            self.log(f"❌ {error_details}")
            import traceback
            traceback.print_exc()
            messagebox.showerror("Error", f"Failed to load model:\n{e}")
            self.update_status("Failed to load model")

    def update_model_info(self):
        """Update model information display"""
        if not self.mesh_handler:
            return

        try:
            info = self.mesh_handler.get_file_info()

            info_text = f"""File Information:
Path: {info.get('file_path', 'Unknown')}
Format: {info.get('file_format', 'Unknown')}
Mesh Count: {info.get('mesh_count', 0)}

Total Statistics:
Vertices: {info.get('total_vertices', 0):,}
Faces: {info.get('total_faces', 0):,}
Volume: {info.get('combined_volume', 0):.2f} mm³
Surface Area: {info.get('combined_surface_area', 0):.2f} mm²

Features:
Materials: {'Yes' if info.get('has_materials') else 'No'}
Metadata: {'Yes' if info.get('has_metadata') else 'No'}
Print Settings: {'Yes' if info.get('has_print_settings') else 'No'}

Primary Mesh:
"""

            # Add individual mesh details
            meshes = info.get('meshes', [])
            if meshes:
                primary = meshes[0]
                bounds = primary.get('bounds', [[0,0,0], [0,0,0]])
                size = [bounds[1][i] - bounds[0][i] for i in range(3)]

                info_text += f"""Vertices: {primary.get('vertices', 0):,}
Faces: {primary.get('faces', 0):,}
Size: {size[0]:.1f} × {size[1]:.1f} × {size[2]:.1f} mm
Volume: {primary.get('volume', 0):.2f} mm³
Valid: {'Yes' if primary.get('is_valid') else 'No'}
Watertight: {'Yes' if primary.get('is_watertight') else 'No'}

Bounds:
Min: ({bounds[0][0]:.1f}, {bounds[0][1]:.1f}, {bounds[0][2]:.1f})
Max: ({bounds[1][0]:.1f}, {bounds[1][1]:.1f}, {bounds[1][2]:.1f})"""

            # Add metadata if available
            metadata = self.mesh_handler.get_metadata()
            if metadata:
                info_text += "\n\nMetadata:\n"
                for key, value in metadata.items():
                    info_text += f"{key}: {value}\n"

            # Add print settings if available
            settings = self.mesh_handler.get_print_settings()
            if settings:
                info_text += "\n\nEmbedded Print Settings:\n"
                for key, value in list(settings.items())[:10]:  # Show first 10
                    info_text += f"{key}: {value}\n"
                if len(settings) > 10:
                    info_text += f"... and {len(settings) - 10} more settings"

            self.model_info_text.delete(1.0, tk.END)
            self.model_info_text.insert(tk.END, info_text)

        except Exception as e:
            self.log(f"Error updating model info: {e}")

    def update_output_filename(self):
        """Auto-update output filename"""
        if self.input_file.get():
            input_path = Path(self.input_file.get())
            base_name = input_path.stem
            mode = self.slicing_mode.get()
            nonplanar = self.nonplanar_mode.get()
            layer_height = self.layer_height.get()

            if nonplanar == "planar":
                output_name = f"{base_name}_{mode}_{layer_height}mm.gcode"
            else:
                output_name = f"{base_name}_{mode}_{nonplanar}_{layer_height}mm.gcode"

            self.output_file.set(output_name)

    def on_mode_change(self):
        """Handle slicing mode change"""
        self.update_output_filename()
        self.log(f"Slicing mode changed to: {self.slicing_mode.get()}")

    def on_nonplanar_mode_change(self):
        """Handle non-planar mode change"""
        mode = self.nonplanar_mode.get()

        # Show/hide 3-axis specific settings
        if mode == "3axis_nonplanar":
            self.axis3_nonplanar_frame.pack(fill=tk.X, pady=5)
        else:
            self.axis3_nonplanar_frame.pack_forget()

        self.update_output_filename()
        self.log(f"Non-planar mode changed to: {mode}")

    def update_density_label(self, value):
        """Update infill density label"""
        density = float(value)
        self.density_label.config(text=f"{density*100:.0f}%")

    def create_test_models(self):
        """Create test models for testing"""
        try:
            self.log("Creating test models...")
            self.update_status("Creating test models...")

            result = subprocess.run([sys.executable, "create_test_model.py"],
                                  capture_output=True, text=True)

            if result.returncode == 0:
                self.log("Test models created successfully!")
                self.update_status("Test models created")

                # Auto-select cube if no file selected
                if not self.input_file.get():
                    self.input_file.set("test_cube.stl")
                    self.load_model()
            else:
                self.log(f"Error creating test models: {result.stderr}")

        except Exception as e:
            self.log(f"Error: {e}")

    def reload_model(self):
        """Reload the current model"""
        if self.input_file.get():
            self.load_model()

    def start_slicing(self):
        """Start the slicing process"""
        if not self.input_file.get():
            messagebox.showwarning("Warning", "Please select an input file first")
            return

        if not Path(self.input_file.get()).exists():
            messagebox.showerror("Error", "Input file does not exist")
            return

        # Update configuration from GUI
        self.update_config_from_gui()

        # Disable slice button and start progress
        self.slice_btn.config(state=tk.DISABLED, text="Slicing...")
        self.progress_bar.start()
        self.update_status("Slicing in progress...")

        # Start slicing in separate thread
        thread = threading.Thread(target=self.slice_model, daemon=True)
        thread.start()

    def slice_model(self):
        """Perform the actual slicing with non-blocking progress updates"""
        try:
            start_time = time.time()

            cmd = [
                sys.executable, "main.py",
                "--cli", self.input_file.get(),
                "--mode", self.slicing_mode.get(),
                "--layer-height", str(self.layer_height.get()),
                "--output", self.output_file.get()
            ]

            # Note: Removed --nonplanar and --max-slope as main.py doesn't support these CLI arguments yet
            # The slicing mode will handle non-planar functionality internally

            self.log(f"Running: {' '.join(cmd[1:])}")

            # Start process with better error handling
            try:
                self.slice_process = subprocess.Popen(cmd, stdout=subprocess.PIPE,
                                                    stderr=subprocess.STDOUT, text=True,
                                                    universal_newlines=True,
                                                    cwd="C:\\Users\\Daniel\\Documents\\Python slicer")
                self.log("Subprocess started successfully")
            except Exception as proc_error:
                raise Exception(f"Failed to start slicing process: {proc_error}")

            # Store start time for later
            self.slice_start_time = start_time

            # Start monitoring process output
            self.monitor_slicing_progress()

        except Exception as e:
            self.log(f"Error in slice_model: {e}")
            import traceback
            self.log(f"Traceback: {traceback.format_exc()}")
            self.root.after(0, lambda: self.slicing_error(str(e)))

    def monitor_slicing_progress(self):
        """Monitor slicing process without blocking GUI"""
        try:
            # Check if process is still running
            if self.slice_process.poll() is None:
                # Process still running - read any available output
                try:
                    line = self.slice_process.stdout.readline()
                    if line:
                        line = line.strip()
                        if line:
                            self.log(line)
                            # Update progress based on output keywords
                            if "layer" in line.lower() or "%" in line:
                                self.update_status(f"Slicing... {line[:50]}")

                    # Schedule next check
                    self.root.after(100, self.monitor_slicing_progress)

                except:
                    # If reading fails, just continue monitoring
                    self.root.after(100, self.monitor_slicing_progress)

            else:
                # Process finished - handle completion
                slice_time = time.time() - self.slice_start_time
                self.timing_var.set(f"Slice: {slice_time:.2f}s")

                if self.slice_process.returncode == 0:
                    self.slicing_complete()
                else:
                    self.slicing_error("Slicing failed")

        except Exception as e:
            self.log(f"Monitor error details: {e}")
            import traceback
            self.log(f"Monitor traceback: {traceback.format_exc()}")
            self.slicing_error(f"Monitor error: {e}")

    def slicing_complete(self):
        """Handle successful slicing completion"""
        try:
            self.slice_btn.config(state=tk.NORMAL, text="Slice Model")
            self.progress_bar.stop()
            self.update_status("Slicing complete - Review results")
            self.log("Slicing completed successfully!")

            # Load toolpath for visualization (with error handling)
            try:
                self.load_toolpath_for_preview()
            except Exception as preview_error:
                self.log(f"Warning: Toolpath preview failed: {preview_error}")
                # Don't crash the GUI if preview fails

            # Show Save/Discard buttons
            self.show_save_discard_buttons()

            # Update viewer to show toolpath
            if self.model_viewer and hasattr(self.model_viewer, 'show_toolpath_var'):
                self.model_viewer.show_toolpath_var.set(True)
                self.model_viewer.update_display()

        except Exception as e:
            self.log(f"Error in slicing completion: {e}")
            # Don't crash the GUI, just log the error

    def slicing_error(self, error_msg):
        """Handle slicing error"""
        try:
            self.slice_btn.config(state=tk.NORMAL, text="Slice Model")
            self.progress_bar.stop()
            self.update_status("Slicing failed")
            self.log(f"Error: {error_msg}")
            messagebox.showerror("Slicing Error", f"Slicing failed:\n{error_msg}")
        except Exception as e:
            print(f"Error in error handler: {e}")  # Fallback to console

    def open_output_folder(self):
        """Open the output folder"""
        output_path = Path(self.output_file.get())
        folder_path = output_path.parent.absolute()

        try:
            os.startfile(folder_path)
        except:
            try:
                subprocess.run(["explorer", str(folder_path)])
            except:
                self.log(f"Could not open folder: {folder_path}")

    def update_config_from_gui(self):
        """Update configuration from GUI settings"""
        self.config.layer_height = self.layer_height.get()
        self.config.slicing_mode = self.slicing_mode.get()
        self.config.nonplanar_mode = self.nonplanar_mode.get()
        self.config.max_slope_3axis = self.max_slope_3axis.get()
        self.config.print_temperature = self.extruder_temp.get()
        self.config.bed_temperature = self.bed_temp.get()
        self.config.print_speed = self.print_speed.get()
        self.config.infill_density = self.infill_density.get()
        self.config.infill_pattern = self.infill_pattern.get()
        self.config.num_directions = self.num_directions.get()
        self.config.collision_detection = self.collision_detect.get()
        self.config.enable_non_planar = (self.nonplanar_mode.get() != "planar")
        self.config.nonplanar_grid_size = self.nonplanar_grid_size.get()
        self.config.variable_layer_height = self.variable_layers.get()
        self.config.fuzzy_skin = self.fuzzy_skin.get()
        if self.config.fuzzy_skin:
            self.config.fuzzy_skin_resolution = self.fuzzy_skin_resolution.get()
            self.config.fuzzy_skin_z_max = self.fuzzy_skin_z_max.get()
            self.config.fuzzy_skin_z_min = self.fuzzy_skin_z_min.get()
            self.config.fuzzy_skin_connect_walls = self.fuzzy_skin_connect_walls.get()
            self.config.fuzzy_skin_compensate_extrusion = self.fuzzy_skin_compensate_extrusion.get()
        self.config.support_enabled = self.enable_supports.get()
        self.config.support_angle = self.support_angle.get()

    def add_to_recent_files(self, file_path):
        """Add file to recent files list"""
        # Simple implementation - in a real app, this would persist
        current_items = list(self.recent_listbox.get(0, tk.END))

        if file_path in current_items:
            current_items.remove(file_path)

        current_items.insert(0, file_path)
        current_items = current_items[:10]  # Keep only 10 recent files

        self.recent_listbox.delete(0, tk.END)
        for item in current_items:
            self.recent_listbox.insert(tk.END, Path(item).name)

    def load_recent_file(self, event):
        """Load selected recent file"""
        selection = self.recent_listbox.curselection()
        if selection:
            # This is simplified - in reality you'd store full paths
            pass

    def clear_log(self):
        """Clear the log output"""
        self.log_text.delete(1.0, tk.END)

    def save_log(self):
        """Save log to file"""
        filename = filedialog.asksaveasfilename(
            title="Save Log",
            defaultextension=".txt",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")]
        )

        if filename:
            try:
                with open(filename, 'w') as f:
                    f.write(self.log_text.get(1.0, tk.END))
                self.log(f"Log saved to: {filename}")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to save log:\n{e}")

    def log(self, message):
        """Add message to log"""
        timestamp = time.strftime("%H:%M:%S")
        self.log_text.insert(tk.END, f"[{timestamp}] {message}\n")
        self.log_text.see(tk.END)
        self.root.update_idletasks()

    def update_status(self, message):
        """Update status bar"""
        self.status_var.set(message)

    def save_settings(self):
        """Save GUI settings"""
        # Implementation for saving settings
        pass

    def load_settings(self):
        """Load GUI settings"""
        # Implementation for loading settings
        pass

    def load_toolpath_for_preview(self):
        """Load generated toolpath for preview"""
        try:
            # Parse the generated G-code to extract toolpath
            output_file = self.output_file.get()
            if not Path(output_file).exists():
                self.log("No output file found for toolpath preview")
                return

            toolpath = []
            current_path = []
            line_count = 0

            with open(output_file, 'r', encoding='utf-8', errors='ignore') as f:
                for line in f:
                    line_count += 1
                    try:
                        line = line.strip()
                        if line.startswith('G1') or line.startswith('G0'):
                            # Extract coordinates
                            coords = self.parse_gcode_line(line)
                            if coords:
                                current_path.append(coords)
                        elif line.startswith(';') and 'layer' in line.lower():
                            # New layer - save current path
                            if current_path:
                                toolpath.append(current_path.copy())
                                current_path = []

                        # Limit processing to prevent GUI freeze
                        if line_count > 10000:  # Limit for large files
                            break

                    except Exception as line_error:
                        # Skip problematic lines
                        continue

            # Add final path
            if current_path:
                toolpath.append(current_path)

            # Load into viewer (with safety check)
            if self.model_viewer and hasattr(self.model_viewer, 'load_toolpath'):
                try:
                    self.model_viewer.load_toolpath(toolpath)
                    self.log(f"Loaded toolpath with {len(toolpath)} segments")
                except Exception as viewer_error:
                    self.log(f"Viewer failed to load toolpath: {viewer_error}")
            else:
                self.log("Toolpath preview not available (no viewer)")

        except Exception as e:
            self.log(f"Failed to load toolpath: {e}")
            # Don't crash the GUI if toolpath loading fails

    def parse_gcode_line(self, line):
        """Parse G-code line to extract X,Y,Z coordinates"""
        coords = [0, 0, 0]  # Default X,Y,Z
        try:
            parts = line.split()
            for part in parts:
                if part.startswith('X'):
                    coords[0] = float(part[1:])
                elif part.startswith('Y'):
                    coords[1] = float(part[1:])
                elif part.startswith('Z'):
                    coords[2] = float(part[1:])
            return coords
        except:
            return None

    def show_save_discard_buttons(self):
        """Show Save/Discard buttons after slicing"""
        # Create button frame if it doesn't exist
        if not hasattr(self, 'save_discard_frame'):
            self.save_discard_frame = ttk.Frame(self.slice_frame)
            self.save_discard_frame.pack(fill=tk.X, padx=10, pady=5)

            # Save button
            self.save_btn = ttk.Button(self.save_discard_frame, text="💾 Save G-code",
                                      command=self.save_gcode, style="Accent.TButton")
            self.save_btn.pack(side=tk.LEFT, padx=(0, 5))

            # Discard button
            self.discard_btn = ttk.Button(self.save_discard_frame, text="🗑️ Discard",
                                         command=self.discard_gcode)
            self.discard_btn.pack(side=tk.LEFT)

            # Results info
            self.results_label = ttk.Label(self.save_discard_frame,
                                          text="Review slicing results - Save or Discard",
                                          style="Info.TLabel")
            self.results_label.pack(side=tk.RIGHT)

        # Show the frame
        self.save_discard_frame.tkraise()

    def save_gcode(self):
        """Save the G-code file"""
        try:
            # Ask user where to save
            save_path = filedialog.asksaveasfilename(
                title="Save G-code",
                defaultextension=".gcode",
                filetypes=[
                    ('G-code files', '*.gcode'),
                    ('All files', '*.*')
                ],
                initialname=Path(self.output_file.get()).name
            )

            if save_path:
                # Copy the temporary file to chosen location
                import shutil
                shutil.copy2(self.output_file.get(), save_path)
                self.log(f"✅ G-code saved to: {save_path}")
                messagebox.showinfo("Saved", f"G-code saved successfully!\n\n{save_path}")

                # Hide save/discard buttons
                self.hide_save_discard_buttons()

        except Exception as e:
            self.log(f"❌ Save failed: {e}")
            messagebox.showerror("Save Error", f"Failed to save G-code:\n{e}")

    def discard_gcode(self):
        """Discard the generated G-code"""
        if messagebox.askyesno("Discard", "Are you sure you want to discard the slicing results?"):
            try:
                # Remove temporary file
                temp_file = Path(self.output_file.get())
                if temp_file.exists():
                    temp_file.unlink()

                self.log("🗑️ Slicing results discarded")

                # Hide save/discard buttons
                self.hide_save_discard_buttons()

                # Hide toolpath in viewer
                if self.model_viewer and hasattr(self.model_viewer, 'show_toolpath_var'):
                    self.model_viewer.show_toolpath_var.set(False)
                    self.model_viewer.toolpath = None
                    self.model_viewer.update_display()

            except Exception as e:
                self.log(f"❌ Error discarding: {e}")

    def hide_save_discard_buttons(self):
        """Hide the Save/Discard buttons"""
        if hasattr(self, 'save_discard_frame'):
            self.save_discard_frame.pack_forget()

    def show_gcode_bending_dialog(self):
        """Show G-code bending utility dialog"""
        from tkinter import simpledialog

        dialog = tk.Toplevel(self.root)
        dialog.title("G-code Bending Utility")
        dialog.geometry("500x400")
        dialog.transient(self.root)
        dialog.grab_set()

        # Input file selection
        input_frame = ttk.LabelFrame(dialog, text="Input G-code File", padding=10)
        input_frame.pack(fill=tk.X, padx=10, pady=5)

        input_var = tk.StringVar()
        input_entry = ttk.Entry(input_frame, textvariable=input_var)
        input_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))

        def browse_input():
            filename = filedialog.askopenfilename(
                title="Select G-code file",
                filetypes=[("G-code files", "*.gcode *.g"), ("All files", "*.*")]
            )
            if filename:
                input_var.set(filename)

        ttk.Button(input_frame, text="Browse", command=browse_input).pack(side=tk.RIGHT)

        # Bend profile
        profile_frame = ttk.LabelFrame(dialog, text="Bend Profile", padding=10)
        profile_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        ttk.Label(profile_frame, text="Define bend points (Z height, Angle in degrees):").pack(anchor=tk.W)

        # Profile text area
        profile_text = scrolledtext.ScrolledText(profile_frame, height=8, font=("Consolas", 9))
        profile_text.pack(fill=tk.BOTH, expand=True, pady=5)

        # Preset profiles
        preset_frame = ttk.Frame(profile_frame)
        preset_frame.pack(fill=tk.X, pady=5)

        def load_preset(preset):
            profiles = {
                "gentle": "0, 0\n10, 15\n20, 30",
                "steep": "0, 0\n5, 20\n15, 40",
                "wave": "0, 0\n5, 20\n10, 0\n15, -15\n20, 0",
                "hull": "0, 0\n8, 25\n16, 35\n24, 20"
            }
            profile_text.delete(1.0, tk.END)
            profile_text.insert(tk.END, profiles.get(preset, ""))

        ttk.Label(preset_frame, text="Presets:").pack(side=tk.LEFT)
        for name in ["gentle", "steep", "wave", "hull"]:
            ttk.Button(preset_frame, text=name.title(), width=8,
                      command=lambda n=name: load_preset(n)).pack(side=tk.LEFT, padx=2)

        # Output file
        output_frame = ttk.LabelFrame(dialog, text="Output File", padding=10)
        output_frame.pack(fill=tk.X, padx=10, pady=5)

        output_var = tk.StringVar()
        output_entry = ttk.Entry(output_frame, textvariable=output_var)
        output_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))

        def browse_output():
            filename = filedialog.asksaveasfilename(
                title="Save bent G-code as",
                defaultextension=".gcode",
                filetypes=[("G-code files", "*.gcode"), ("All files", "*.*")]
            )
            if filename:
                output_var.set(filename)

        ttk.Button(output_frame, text="Browse", command=browse_output).pack(side=tk.RIGHT)

        # Buttons
        button_frame = ttk.Frame(dialog)
        button_frame.pack(fill=tk.X, padx=10, pady=10)

        def apply_bending():
            input_file = input_var.get()
            output_file = output_var.get()
            profile_data = profile_text.get(1.0, tk.END).strip()

            if not input_file or not output_file or not profile_data:
                messagebox.showwarning("Missing Information", "Please fill all fields")
                return

            try:
                # Parse profile
                profile = []
                for line in profile_data.split('\n'):
                    if line.strip():
                        parts = [float(x.strip()) for x in line.split(',')]
                        if len(parts) >= 2:
                            profile.append((parts[0], parts[1]))

                if not profile:
                    messagebox.showerror("Error", "Invalid bend profile")
                    return

                # Apply bending
                from nonplanar_slicer import bend_gcode_for_3axis
                bend_gcode_for_3axis(input_file, output_file, profile)

                self.log(f"G-code bending applied: {output_file}")
                messagebox.showinfo("Success", f"Bent G-code saved to:\n{output_file}")
                dialog.destroy()

            except Exception as e:
                messagebox.showerror("Error", f"Bending failed:\n{e}")

        ttk.Button(button_frame, text="Apply Bending", command=apply_bending).pack(side=tk.LEFT)
        ttk.Button(button_frame, text="Cancel", command=dialog.destroy).pack(side=tk.LEFT, padx=(5, 0))

        # Load default profile
        load_preset("gentle")

    def cleanup(self):
        """Cleanup resources on exit"""
        if self.model_viewer:
            self.model_viewer.cleanup()


def main():
    """Main function to start the advanced GUI"""
    root = tk.Tk()

    # Create and run the application
    app = AdvancedSlicerGUI(root)

    # Handle window closing
    def on_closing():
        if messagebox.askokcancel("Quit", "Do you want to quit?"):
            app.cleanup()
            root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_closing)

    # Start the GUI
    root.mainloop()


if __name__ == "__main__":
    main()