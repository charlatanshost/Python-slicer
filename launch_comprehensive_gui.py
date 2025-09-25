#!/usr/bin/env python3
"""
Launch Comprehensive GUI
========================

Launcher for the full-featured comprehensive GUI.
"""

import sys
import os
from pathlib import Path

# Add src to path
src_path = Path(__file__).parent / "src"
sys.path.insert(0, str(src_path))

def main():
    """Launch the comprehensive GUI."""
    try:
        print("Starting Comprehensive 5-Axis Slicer GUI...")
        print("(Full-featured interface with all advanced options)")

        from PyQt6.QtWidgets import QApplication
        from gui.comprehensive_slicer import ComprehensiveSlicerGUI

        app = QApplication(sys.argv)
        window = ComprehensiveSlicerGUI()
        window.show()
        sys.exit(app.exec())

    except Exception as e:
        print(f"Error launching comprehensive GUI: {e}")
        import traceback
        traceback.print_exc()

        print("\nTry using the clean GUI instead:")
        print("  python main.py")

if __name__ == "__main__":
    main()