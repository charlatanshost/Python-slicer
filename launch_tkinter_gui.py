#!/usr/bin/env python3
"""
Launch Tkinter GUI
==================

Safe launcher for the Tkinter advanced slicer GUI.
"""

import sys
import os
from pathlib import Path

# Add src to path
src_path = Path(__file__).parent / "src"
sys.path.insert(0, str(src_path))

def main():
    """Launch the Tkinter GUI safely."""
    try:
        print("Starting Advanced 5-Axis Slicer (Tkinter GUI)")
        print("=" * 50)

        # Import and start the GUI
        from gui.advanced_slicer_gui import main as gui_main

        print("GUI module imported successfully")
        print("Starting GUI...")

        gui_main()

    except Exception as e:
        print(f"Error launching Tkinter GUI: {e}")
        import traceback
        traceback.print_exc()

        print("\nTry using the PyQt6 GUI instead:")
        print("  python main.py")
        print("  or")
        print("  run_advanced_gui.bat")

if __name__ == "__main__":
    main()