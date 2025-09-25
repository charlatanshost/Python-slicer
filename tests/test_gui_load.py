#!/usr/bin/env python3
"""Test GUI loading process"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from advanced_mesh_handler import AdvancedMeshHandler
from model_viewer import ModelViewer3D, SimpleModelViewer
import traceback
import time

class TestGUI:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Test Mesh Loading")
        self.root.geometry("600x400")

        # Create UI
        self.create_widgets()

        # Initialize viewer
        self.model_viewer = None
        self.init_viewer()

    def create_widgets(self):
        """Create test interface"""
        # Load button
        load_btn = ttk.Button(self.root, text="Load File", command=self.load_file)
        load_btn.pack(pady=10)

        # Status
        self.status_var = tk.StringVar(value="Ready")
        status_label = ttk.Label(self.root, textvariable=self.status_var)
        status_label.pack(pady=5)

        # Log area
        self.log_text = tk.Text(self.root, height=20, width=80)
        self.log_text.pack(pady=10, padx=10, fill="both", expand=True)

    def init_viewer(self):
        """Initialize 3D viewer"""
        try:
            # Create frame for viewer
            viewer_frame = ttk.Frame(self.root)
            viewer_frame.pack(fill="both", expand=True)

            self.log("Attempting to initialize 3D viewer...")
            self.model_viewer = ModelViewer3D(viewer_frame, width=400, height=300)
            self.log("✅ Advanced 3D viewer initialized successfully")

        except Exception as e:
            self.log(f"❌ Advanced 3D viewer failed: {e}")
            try:
                self.model_viewer = SimpleModelViewer(viewer_frame)
                self.log("✅ Simple viewer initialized as fallback")
            except Exception as e2:
                self.log(f"❌ All viewers failed: {e2}")
                self.model_viewer = None

    def log(self, message):
        """Add message to log"""
        self.log_text.insert(tk.END, f"{message}\n")
        self.log_text.see(tk.END)
        self.root.update()

    def load_file(self):
        """Test file loading"""
        file_path = filedialog.askopenfilename(
            title="Select 3D model file",
            filetypes=[
                ('All supported', '*.stl *.obj *.3mf *.amf *.ply *.off'),
                ('STL files', '*.stl'),
                ('3MF files', '*.3mf'),
                ('All files', '*.*')
            ]
        )

        if not file_path:
            return

        self.status_var.set("Loading...")
        self.log(f"\n📁 Loading file: {file_path}")

        try:
            # Step 1: Create handler
            self.log("Step 1: Creating AdvancedMeshHandler...")
            start_time = time.time()
            handler = AdvancedMeshHandler(file_path)
            load_time = time.time() - start_time
            self.log(f"✅ Handler created in {load_time:.2f}s")

            # Step 2: Check mesh
            self.log("Step 2: Checking mesh...")
            if handler.mesh:
                v_count = len(handler.mesh.vertices)
                f_count = len(handler.mesh.faces)
                self.log(f"✅ Mesh loaded: {v_count:,} vertices, {f_count:,} faces")

                # Step 3: Load into viewer
                self.log("Step 3: Loading into 3D viewer...")
                if self.model_viewer:
                    try:
                        result = self.model_viewer.load_mesh(handler.mesh)
                        if result is not False:
                            self.log("✅ Mesh loaded into viewer successfully")
                        else:
                            self.log("❌ Viewer failed to load mesh")
                    except Exception as viewer_error:
                        self.log(f"❌ Viewer error: {viewer_error}")
                        traceback.print_exc()
                else:
                    self.log("❌ No 3D viewer available")

                self.status_var.set("✅ Loaded successfully")

            else:
                self.log("❌ No mesh data loaded")
                self.status_var.set("❌ Load failed")

        except Exception as e:
            self.log(f"❌ Loading failed: {e}")
            traceback.print_exc()
            self.status_var.set("❌ Error")

    def run(self):
        """Start the test GUI"""
        self.root.mainloop()

if __name__ == "__main__":
    app = TestGUI()
    app.run()