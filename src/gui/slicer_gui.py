#!/usr/bin/env python3
"""
5-Axis Slicer GUI
A user-friendly graphical interface for the 5-axis slicer
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
import threading
import subprocess
import sys
import os
from pathlib import Path
import json

from config import SlicerConfig
from mesh_handler import MeshHandler


class SlicerGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("5-Axis Python Slicer")
        self.root.geometry("800x700")

        # Variables
        self.input_file = tk.StringVar()
        self.output_file = tk.StringVar(value="output.gcode")
        self.slicing_mode = tk.StringVar(value="3axis")
        self.layer_height = tk.DoubleVar(value=0.2)

        # Configuration
        self.config = SlicerConfig()

        # Initialize GUI first
        self.create_widgets()

        # Then load settings and update
        self.load_settings()
        self.update_output_filename()

    def create_widgets(self):
        """Create and layout all GUI widgets"""

        # Main notebook for tabs
        notebook = ttk.Notebook(self.root)
        notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # Main tab
        main_frame = ttk.Frame(notebook)
        notebook.add(main_frame, text="Slicing")

        # Settings tab
        settings_frame = ttk.Frame(notebook)
        notebook.add(settings_frame, text="Settings")

        # About tab
        about_frame = ttk.Frame(notebook)
        notebook.add(about_frame, text="About")

        self.create_main_tab(main_frame)
        self.create_settings_tab(settings_frame)
        self.create_about_tab(about_frame)

    def create_main_tab(self, parent):
        """Create the main slicing interface"""

        # Title
        title_label = ttk.Label(parent, text="5-Axis Python Slicer",
                               font=("Arial", 16, "bold"))
        title_label.pack(pady=10)

        # File selection frame
        file_frame = ttk.LabelFrame(parent, text="Input Model", padding=10)
        file_frame.pack(fill=tk.X, padx=10, pady=5)

        # Input file selection
        input_frame = ttk.Frame(file_frame)
        input_frame.pack(fill=tk.X)

        ttk.Label(input_frame, text="STL/OBJ File:").pack(side=tk.LEFT)
        input_entry = ttk.Entry(input_frame, textvariable=self.input_file, width=50)
        input_entry.pack(side=tk.LEFT, padx=(10, 5), fill=tk.X, expand=True)

        browse_btn = ttk.Button(input_frame, text="Browse...",
                               command=self.browse_input_file)
        browse_btn.pack(side=tk.RIGHT)

        # Model info display
        self.info_frame = ttk.Frame(file_frame)
        self.info_frame.pack(fill=tk.X, pady=(10, 0))

        self.info_text = tk.Text(self.info_frame, height=4, wrap=tk.WORD)
        self.info_text.pack(fill=tk.X)
        self.info_text.config(state=tk.DISABLED)

        # Slicing settings frame
        settings_frame = ttk.LabelFrame(parent, text="Slicing Settings", padding=10)
        settings_frame.pack(fill=tk.X, padx=10, pady=5)

        # Slicing mode
        mode_frame = ttk.Frame(settings_frame)
        mode_frame.pack(fill=tk.X, pady=2)

        ttk.Label(mode_frame, text="Slicing Mode:").pack(side=tk.LEFT)
        mode_combo = ttk.Combobox(mode_frame, textvariable=self.slicing_mode,
                                 values=["3axis", "3plus2", "5axis"],
                                 state="readonly", width=15)
        mode_combo.pack(side=tk.LEFT, padx=(10, 0))
        mode_combo.bind('<<ComboboxSelected>>', self.on_mode_change)

        # Mode description
        self.mode_desc = ttk.Label(mode_frame, text="Traditional horizontal layer slicing")
        self.mode_desc.pack(side=tk.LEFT, padx=(20, 0))

        # Layer height
        layer_frame = ttk.Frame(settings_frame)
        layer_frame.pack(fill=tk.X, pady=2)

        ttk.Label(layer_frame, text="Layer Height (mm):").pack(side=tk.LEFT)
        layer_spin = ttk.Spinbox(layer_frame, from_=0.05, to=1.0, increment=0.05,
                                textvariable=self.layer_height, width=10, format="%.2f")
        layer_spin.pack(side=tk.LEFT, padx=(10, 0))

        # Quick presets
        preset_frame = ttk.Frame(layer_frame)
        preset_frame.pack(side=tk.RIGHT)

        ttk.Label(preset_frame, text="Presets:").pack(side=tk.LEFT)
        ttk.Button(preset_frame, text="Fine (0.15)", width=12,
                  command=lambda: self.layer_height.set(0.15)).pack(side=tk.LEFT, padx=2)
        ttk.Button(preset_frame, text="Normal (0.2)", width=12,
                  command=lambda: self.layer_height.set(0.2)).pack(side=tk.LEFT, padx=2)
        ttk.Button(preset_frame, text="Fast (0.3)", width=12,
                  command=lambda: self.layer_height.set(0.3)).pack(side=tk.LEFT, padx=2)

        # Output settings frame
        output_frame = ttk.LabelFrame(parent, text="Output", padding=10)
        output_frame.pack(fill=tk.X, padx=10, pady=5)

        # Output file
        out_frame = ttk.Frame(output_frame)
        out_frame.pack(fill=tk.X)

        ttk.Label(out_frame, text="Output File:").pack(side=tk.LEFT)
        output_entry = ttk.Entry(out_frame, textvariable=self.output_file, width=50)
        output_entry.pack(side=tk.LEFT, padx=(10, 5), fill=tk.X, expand=True)

        save_btn = ttk.Button(out_frame, text="Save As...",
                             command=self.browse_output_file)
        save_btn.pack(side=tk.RIGHT)

        # Action buttons frame
        action_frame = ttk.Frame(parent)
        action_frame.pack(fill=tk.X, padx=10, pady=10)

        # Test models button
        test_btn = ttk.Button(action_frame, text="Create Test Models",
                             command=self.create_test_models)
        test_btn.pack(side=tk.LEFT)

        # Slice button
        self.slice_btn = ttk.Button(action_frame, text="Slice Model",
                                   command=self.start_slicing, style="Accent.TButton")
        self.slice_btn.pack(side=tk.RIGHT, padx=(0, 10))

        # Progress bar
        self.progress = ttk.Progressbar(action_frame, mode='indeterminate')
        self.progress.pack(side=tk.RIGHT, padx=(0, 10), fill=tk.X, expand=True)

        # Log output frame
        log_frame = ttk.LabelFrame(parent, text="Output Log", padding=5)
        log_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        self.log_text = scrolledtext.ScrolledText(log_frame, height=12, wrap=tk.WORD)
        self.log_text.pack(fill=tk.BOTH, expand=True)

        # Status bar
        self.status_var = tk.StringVar(value="Ready")
        status_bar = ttk.Label(parent, textvariable=self.status_var,
                              relief=tk.SUNKEN, anchor=tk.W)
        status_bar.pack(fill=tk.X, side=tk.BOTTOM)

    def create_settings_tab(self, parent):
        """Create the settings configuration tab"""

        # Create scrollable frame
        canvas = tk.Canvas(parent)
        scrollbar = ttk.Scrollbar(parent, orient="vertical", command=canvas.yview)
        scrollable_frame = ttk.Frame(canvas)

        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )

        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        # Print settings
        print_frame = ttk.LabelFrame(scrollable_frame, text="Print Settings", padding=10)
        print_frame.pack(fill=tk.X, padx=10, pady=5)

        self.create_setting_row(print_frame, "Print Temperature (°C):", "print_temperature", 150, 300)
        self.create_setting_row(print_frame, "Bed Temperature (°C):", "bed_temperature", 0, 120)
        self.create_setting_row(print_frame, "Print Speed (mm/s):", "print_speed", 10, 200)
        self.create_setting_row(print_frame, "Travel Speed (mm/s):", "travel_speed", 50, 300)

        # Material settings
        material_frame = ttk.LabelFrame(scrollable_frame, text="Material Settings", padding=10)
        material_frame.pack(fill=tk.X, padx=10, pady=5)

        self.create_setting_row(material_frame, "Nozzle Diameter (mm):", "nozzle_diameter", 0.1, 2.0, 0.1)
        self.create_setting_row(material_frame, "Filament Diameter (mm):", "filament_diameter", 1.0, 3.0, 0.05)
        self.create_setting_row(material_frame, "Extrusion Multiplier:", "extrusion_multiplier", 0.5, 2.0, 0.05)

        # Perimeter settings
        perimeter_frame = ttk.LabelFrame(scrollable_frame, text="Perimeter Settings", padding=10)
        perimeter_frame.pack(fill=tk.X, padx=10, pady=5)

        self.create_setting_row(perimeter_frame, "Perimeter Count:", "perimeter_count", 1, 10, 1, is_int=True)
        self.create_setting_row(perimeter_frame, "Perimeter Overlap:", "perimeter_overlap", 0.0, 0.5, 0.05)

        # Infill settings
        infill_frame = ttk.LabelFrame(scrollable_frame, text="Infill Settings", padding=10)
        infill_frame.pack(fill=tk.X, padx=10, pady=5)

        self.create_setting_row(infill_frame, "Infill Density:", "infill_density", 0.0, 1.0, 0.05)

        # Infill pattern
        pattern_frame = ttk.Frame(infill_frame)
        pattern_frame.pack(fill=tk.X, pady=2)

        ttk.Label(pattern_frame, text="Infill Pattern:").pack(side=tk.LEFT)
        self.pattern_var = tk.StringVar(value=self.config.infill_pattern)
        pattern_combo = ttk.Combobox(pattern_frame, textvariable=self.pattern_var,
                                    values=["lines", "grid", "triangles", "gyroid"],
                                    state="readonly", width=15)
        pattern_combo.pack(side=tk.LEFT, padx=(10, 0))

        self.create_setting_row(infill_frame, "Infill Angle (°):", "infill_angle", 0, 180, 15)

        # 5-axis settings
        axis5_frame = ttk.LabelFrame(scrollable_frame, text="5-Axis Settings", padding=10)
        axis5_frame.pack(fill=tk.X, padx=10, pady=5)

        self.create_setting_row(axis5_frame, "Number of Directions:", "num_directions", 2, 10, 1, is_int=True)

        # Save/Load buttons
        button_frame = ttk.Frame(scrollable_frame)
        button_frame.pack(fill=tk.X, padx=10, pady=10)

        ttk.Button(button_frame, text="Save Settings",
                  command=self.save_settings).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(button_frame, text="Load Settings",
                  command=self.load_settings).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="Reset to Defaults",
                  command=self.reset_settings).pack(side=tk.LEFT, padx=5)

    def create_setting_row(self, parent, label_text, config_attr, min_val, max_val, increment=1, is_int=False):
        """Create a setting row with label and spinbox"""
        frame = ttk.Frame(parent)
        frame.pack(fill=tk.X, pady=2)

        ttk.Label(frame, text=label_text, width=25, anchor=tk.W).pack(side=tk.LEFT)

        current_value = getattr(self.config, config_attr)
        var = tk.IntVar(value=current_value) if is_int else tk.DoubleVar(value=current_value)

        format_str = "%.0f" if is_int else "%.3f"
        spinbox = ttk.Spinbox(frame, from_=min_val, to=max_val, increment=increment,
                             textvariable=var, width=10, format=format_str)
        spinbox.pack(side=tk.LEFT, padx=(10, 0))

        # Store reference to update config later
        setattr(self, f"{config_attr}_var", var)

    def create_about_tab(self, parent):
        """Create the about/help tab"""

        # About text
        about_text = """
5-Axis Python Slicer
===================

A comprehensive 5-axis 3D printer slicer built from scratch in Python.

Features:
• 3-Axis traditional horizontal slicing
• 3+2 indexed slicing for support-free printing
• 5-Axis continuous multidirectional slicing
• Multiple infill patterns (lines, grid, triangles, gyroid)
• Configurable print settings
• G-code generation for various machine types

Usage:
1. Load an STL or OBJ file
2. Choose slicing mode and settings
3. Click "Slice Model" to generate G-code
4. Load the G-code in your slicer or send to printer

Slicing Modes:
• 3-Axis: Traditional layer-by-layer slicing
• 3+2: Fixed rotary positions between 3-axis sessions
• 5-Axis: Continuous multidirectional slicing

For more information, see README.md in the project folder.

Created as an educational project demonstrating 5-axis slicing concepts.
        """

        text_widget = scrolledtext.ScrolledText(parent, wrap=tk.WORD, font=("Consolas", 10))
        text_widget.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        text_widget.insert(tk.END, about_text.strip())
        text_widget.config(state=tk.DISABLED)

    def browse_input_file(self):
        """Browse for input STL/OBJ file"""
        filetypes = [
            ("3D Model files", "*.stl *.STL *.obj *.OBJ"),
            ("STL files", "*.stl *.STL"),
            ("OBJ files", "*.obj *.OBJ"),
            ("All files", "*.*")
        ]

        filename = filedialog.askopenfilename(
            title="Select 3D Model File",
            filetypes=filetypes
        )

        if filename:
            self.input_file.set(filename)
            self.update_output_filename()
            self.load_model_info()

    def browse_output_file(self):
        """Browse for output G-code file"""
        filename = filedialog.asksaveasfilename(
            title="Save G-code As",
            defaultextension=".gcode",
            filetypes=[("G-code files", "*.gcode"), ("All files", "*.*")]
        )

        if filename:
            self.output_file.set(filename)

    def update_output_filename(self):
        """Auto-update output filename based on input and mode"""
        input_path = Path(self.input_file.get())
        if input_path.name:
            base_name = input_path.stem
            mode = self.slicing_mode.get()
            output_name = f"{base_name}_{mode}.gcode"
            self.output_file.set(output_name)

    def on_mode_change(self, event=None):
        """Handle slicing mode change"""
        mode = self.slicing_mode.get()
        descriptions = {
            "3axis": "Traditional horizontal layer slicing",
            "3plus2": "Fixed rotary positions for support-free printing",
            "5axis": "Continuous multidirectional slicing"
        }
        self.mode_desc.config(text=descriptions.get(mode, ""))
        self.update_output_filename()

    def load_model_info(self):
        """Load and display model information"""
        input_file = self.input_file.get()
        if not input_file or not Path(input_file).exists():
            return

        try:
            self.log("Loading model information...")
            mesh_handler = MeshHandler(input_file)
            info = mesh_handler.get_mesh_info()

            info_text = f"""Model: {Path(input_file).name}
Vertices: {info['vertices']:,}
Faces: {info['faces']:,}
Size: {info['size'][0]:.1f} × {info['size'][1]:.1f} × {info['size'][2]:.1f} mm
Volume: {info['volume']:.2f} mm³
Surface Area: {info['surface_area']:.2f} mm²
Valid: {'Yes' if info['is_valid'] else 'No'}
Watertight: {'Yes' if info['is_watertight'] else 'No'}"""

            self.info_text.config(state=tk.NORMAL)
            self.info_text.delete(1.0, tk.END)
            self.info_text.insert(tk.END, info_text)
            self.info_text.config(state=tk.DISABLED)

            self.log("Model loaded successfully")

        except Exception as e:
            self.log(f"Error loading model: {e}")
            messagebox.showerror("Error", f"Failed to load model:\n{e}")

    def create_test_models(self):
        """Create test models for testing"""
        try:
            self.log("Creating test models...")
            self.update_status("Creating test models...")

            # Run create_test_model.py
            result = subprocess.run([sys.executable, "create_test_model.py"],
                                  capture_output=True, text=True)

            if result.returncode == 0:
                self.log("Test models created successfully!")
                self.log("Available: test_cube.stl, test_cylinder.stl, test_sphere.stl")
                self.update_status("Test models created")

                # Auto-select cube if no file selected
                if not self.input_file.get():
                    self.input_file.set("test_cube.stl")
                    self.update_output_filename()
                    self.load_model_info()
            else:
                self.log(f"Error creating test models: {result.stderr}")

        except Exception as e:
            self.log(f"Error: {e}")

    def start_slicing(self):
        """Start the slicing process in a separate thread"""
        if not self.input_file.get():
            messagebox.showwarning("Warning", "Please select an input file first")
            return

        if not Path(self.input_file.get()).exists():
            messagebox.showerror("Error", "Input file does not exist")
            return

        # Update config from GUI
        self.update_config_from_gui()

        # Disable slice button and start progress
        self.slice_btn.config(state=tk.DISABLED)
        self.progress.start()
        self.update_status("Slicing...")

        # Start slicing in separate thread
        thread = threading.Thread(target=self.slice_model)
        thread.daemon = True
        thread.start()

    def slice_model(self):
        """Perform the actual slicing (runs in separate thread)"""
        try:
            cmd = [
                sys.executable, "main.py",
                self.input_file.get(),
                "--mode", self.slicing_mode.get(),
                "--layer-height", str(self.layer_height.get()),
                "-o", self.output_file.get()
            ]

            self.log(f"Running: {' '.join(cmd[1:])}")

            process = subprocess.Popen(cmd, stdout=subprocess.PIPE,
                                     stderr=subprocess.STDOUT, text=True,
                                     universal_newlines=True)

            # Read output line by line
            for line in process.stdout:
                line = line.strip()
                if line:
                    self.root.after(0, lambda l=line: self.log(l))

            process.wait()

            if process.returncode == 0:
                self.root.after(0, lambda: self.slicing_complete())
            else:
                self.root.after(0, lambda: self.slicing_error("Slicing failed"))

        except Exception as e:
            self.root.after(0, lambda: self.slicing_error(str(e)))

    def slicing_complete(self):
        """Handle successful slicing completion"""
        self.slice_btn.config(state=tk.NORMAL)
        self.progress.stop()
        self.update_status("Slicing complete!")
        self.log("✓ Slicing completed successfully!")

        # Ask if user wants to view the output
        if messagebox.askyesno("Complete",
                              f"Slicing completed!\n\nOutput saved to: {self.output_file.get()}\n\nOpen output folder?"):
            self.open_output_folder()

    def slicing_error(self, error_msg):
        """Handle slicing error"""
        self.slice_btn.config(state=tk.NORMAL)
        self.progress.stop()
        self.update_status("Slicing failed")
        self.log(f"✗ Error: {error_msg}")
        messagebox.showerror("Slicing Error", f"Slicing failed:\n{error_msg}")

    def open_output_folder(self):
        """Open the folder containing the output file"""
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
        # Update settings from settings tab if variables exist
        if hasattr(self, 'print_temperature_var'):
            self.config.print_temperature = int(self.print_temperature_var.get())
        if hasattr(self, 'bed_temperature_var'):
            self.config.bed_temperature = int(self.bed_temperature_var.get())
        if hasattr(self, 'print_speed_var'):
            self.config.print_speed = float(self.print_speed_var.get())
        if hasattr(self, 'travel_speed_var'):
            self.config.travel_speed = float(self.travel_speed_var.get())
        if hasattr(self, 'nozzle_diameter_var'):
            self.config.nozzle_diameter = float(self.nozzle_diameter_var.get())
        if hasattr(self, 'filament_diameter_var'):
            self.config.filament_diameter = float(self.filament_diameter_var.get())
        if hasattr(self, 'extrusion_multiplier_var'):
            self.config.extrusion_multiplier = float(self.extrusion_multiplier_var.get())
        if hasattr(self, 'perimeter_count_var'):
            self.config.perimeter_count = int(self.perimeter_count_var.get())
        if hasattr(self, 'perimeter_overlap_var'):
            self.config.perimeter_overlap = float(self.perimeter_overlap_var.get())
        if hasattr(self, 'infill_density_var'):
            self.config.infill_density = float(self.infill_density_var.get())
        if hasattr(self, 'pattern_var'):
            self.config.infill_pattern = self.pattern_var.get()
        if hasattr(self, 'infill_angle_var'):
            self.config.infill_angle = float(self.infill_angle_var.get())
        if hasattr(self, 'num_directions_var'):
            self.config.num_directions = int(self.num_directions_var.get())

    def save_settings(self):
        """Save current settings to file"""
        try:
            self.update_config_from_gui()

            settings = {
                'print_temperature': self.config.print_temperature,
                'bed_temperature': self.config.bed_temperature,
                'print_speed': self.config.print_speed,
                'travel_speed': self.config.travel_speed,
                'nozzle_diameter': self.config.nozzle_diameter,
                'filament_diameter': self.config.filament_diameter,
                'extrusion_multiplier': self.config.extrusion_multiplier,
                'perimeter_count': self.config.perimeter_count,
                'perimeter_overlap': self.config.perimeter_overlap,
                'infill_density': self.config.infill_density,
                'infill_pattern': self.config.infill_pattern,
                'infill_angle': self.config.infill_angle,
                'num_directions': self.config.num_directions
            }

            with open('slicer_settings.json', 'w') as f:
                json.dump(settings, f, indent=2)

            self.log("Settings saved successfully")
            messagebox.showinfo("Success", "Settings saved to slicer_settings.json")

        except Exception as e:
            self.log(f"Error saving settings: {e}")
            messagebox.showerror("Error", f"Failed to save settings:\n{e}")

    def load_settings(self):
        """Load settings from file"""
        try:
            if Path('slicer_settings.json').exists():
                with open('slicer_settings.json', 'r') as f:
                    settings = json.load(f)

                # Update config
                for key, value in settings.items():
                    if hasattr(self.config, key):
                        setattr(self.config, key, value)

                # Update GUI variables if they exist
                for key, value in settings.items():
                    var_name = f"{key}_var"
                    if hasattr(self, var_name):
                        getattr(self, var_name).set(value)

                self.log("Settings loaded successfully")
            else:
                self.log("No saved settings found, using defaults")

        except Exception as e:
            self.log(f"Error loading settings: {e}")

    def reset_settings(self):
        """Reset settings to defaults"""
        if messagebox.askyesno("Confirm", "Reset all settings to defaults?"):
            self.config = SlicerConfig()

            # Update GUI variables
            if hasattr(self, 'print_temperature_var'):
                self.print_temperature_var.set(self.config.print_temperature)
            if hasattr(self, 'bed_temperature_var'):
                self.bed_temperature_var.set(self.config.bed_temperature)
            # ... (update other variables similarly)

            self.log("Settings reset to defaults")

    def log(self, message):
        """Add message to log output"""
        self.log_text.insert(tk.END, f"{message}\n")
        self.log_text.see(tk.END)
        self.root.update_idletasks()

    def update_status(self, message):
        """Update status bar"""
        self.status_var.set(message)


def main():
    """Main function to start the GUI"""
    root = tk.Tk()

    # Set up style
    style = ttk.Style()

    # Try to use a modern theme
    try:
        style.theme_use("vista")  # Windows
    except:
        try:
            style.theme_use("clam")  # Cross-platform
        except:
            pass  # Use default

    # Create and run the application
    app = SlicerGUI(root)

    # Handle window closing
    def on_closing():
        if messagebox.askokcancel("Quit", "Do you want to quit?"):
            root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_closing)

    # Start the GUI
    root.mainloop()


if __name__ == "__main__":
    main()