#!/usr/bin/env python3
"""
Launch the 5-Axis Slicer with reliable 2D preview
This launcher ensures the best user experience by using matplotlib-based preview
"""

import sys
import os
from pathlib import Path

def main():
    """Launch the slicer with optimal settings."""
    print("Launching 5-Axis Slicer with 2D Preview...")

    # Add src directory to Python path
    src_path = Path(__file__).parent / "src"
    sys.path.insert(0, str(src_path))

    try:
        # Check dependencies
        missing_deps = []

        try:
            import PyQt6
        except ImportError:
            missing_deps.append("PyQt6")

        try:
            import matplotlib
        except ImportError:
            missing_deps.append("matplotlib")

        try:
            import trimesh
        except ImportError:
            missing_deps.append("trimesh")

        try:
            import numpy
        except ImportError:
            missing_deps.append("numpy")

        if missing_deps:
            print(f"Missing dependencies: {', '.join(missing_deps)}")
            print("Please install with: pip install -r requirements.txt")
            return False

        print("OK - All dependencies available")

        # Launch the GUI
        from PyQt6.QtWidgets import QApplication
        from gui.clean_slicer_gui import Clean5AxisSlicerGUI

        app = QApplication(sys.argv)
        app.setApplicationName("5-Axis Slicer")
        app.setApplicationDisplayName("5-Axis Python Slicer")

        # Create main window
        window = Clean5AxisSlicerGUI()

        print("OK - GUI initialized with 2D matplotlib preview")
        print("OK - Ready for use - no OpenGL drivers required!")
        print("\nFeatures available:")
        print("  - Load and slice 3D models")
        print("  - 2D layer preview (top view)")
        print("  - Layer scrubbing with slider")
        print("  - Cumulative layer display")
        print("  - Toolpath visualization")
        print("  - Professional slicer interface")

        # Show window and run
        window.show()
        return app.exec()

    except Exception as e:
        print(f"Error launching slicer: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = main()
    if not success:
        input("Press Enter to exit...")
        sys.exit(1)