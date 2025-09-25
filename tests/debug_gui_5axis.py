#!/usr/bin/env python3
"""
Debug script to test 5-axis continuous selection in GUI
"""

import tkinter as tk
from advanced_slicer_gui import AdvancedSlicerGUI
import subprocess
import sys

def test_5axis_gui_config():
    """Test what happens when 5-axis continuous is selected"""
    print("Testing 5-axis continuous GUI configuration...")

    # Create GUI instance without showing window
    root = tk.Tk()
    root.withdraw()  # Hide window

    try:
        gui = AdvancedSlicerGUI(root)

        # Set 5-axis continuous mode
        gui.slicing_mode.set("5axis")
        gui.nonplanar_mode.set("planar")  # Default
        gui.input_file.set("test_cube.stl")
        gui.output_file.set("debug_5axis.gcode")

        # Update config from GUI
        gui.update_config_from_gui()

        print(f"Slicing mode: {gui.config.slicing_mode}")
        print(f"Non-planar mode: {gui.config.nonplanar_mode}")
        print(f"Layer height: {gui.config.layer_height}")

        # Test command generation manually
        cmd = [
            sys.executable, "main.py",
            gui.input_file.get(),
            "--mode", gui.slicing_mode.get(),
            "--nonplanar", gui.nonplanar_mode.get(),
            "--layer-height", str(gui.layer_height.get()),
            "-o", gui.output_file.get()
        ]

        print(f"Generated command: {' '.join(cmd)}")

        # Test if this command works
        print("Testing command execution...")
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=15)

        if result.returncode == 0:
            print("SUCCESS - Command executed without issues")
            return True
        else:
            print(f"FAILED - Return code: {result.returncode}")
            print(f"STDOUT: {result.stdout[-500:]}")  # Last 500 chars
            print(f"STDERR: {result.stderr[-500:]}")
            return False

    except Exception as e:
        print(f"ERROR: {e}")
        import traceback
        traceback.print_exc()
        return False

    finally:
        root.destroy()

def test_5axis_nonplanar_config():
    """Test 5-axis with non-planar mode"""
    print("\nTesting 5-axis with non-planar mode...")

    root = tk.Tk()
    root.withdraw()

    try:
        gui = AdvancedSlicerGUI(root)

        # Set 5-axis non-planar mode
        gui.slicing_mode.set("5axis")
        gui.nonplanar_mode.set("5axis_nonplanar")
        gui.input_file.set("test_cube.stl")
        gui.output_file.set("debug_5axis_nonplanar.gcode")

        # Update config
        gui.update_config_from_gui()

        # Test command generation
        cmd = [
            sys.executable, "main.py",
            gui.input_file.get(),
            "--mode", gui.slicing_mode.get(),
            "--nonplanar", gui.nonplanar_mode.get(),
            "--layer-height", str(gui.layer_height.get()),
            "-o", gui.output_file.get()
        ]

        print(f"Generated command: {' '.join(cmd)}")

        # Test execution
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=15)

        if result.returncode == 0:
            print("SUCCESS - 5-axis non-planar worked")
            return True
        else:
            print(f"FAILED - Return code: {result.returncode}")
            print(f"STDERR: {result.stderr[-500:]}")
            return False

    except Exception as e:
        print(f"ERROR: {e}")
        return False

    finally:
        root.destroy()

def main():
    """Run debug tests"""
    print("5-Axis GUI Debug Test")
    print("=" * 30)

    success1 = test_5axis_gui_config()
    success2 = test_5axis_nonplanar_config()

    if success1 and success2:
        print("\nBoth 5-axis modes work correctly")
        print("The issue might be in GUI interaction, not the core slicing")
    else:
        print("\nFound issues with 5-axis modes")

if __name__ == "__main__":
    main()