#!/usr/bin/env python3
"""
Advanced 5-Axis Python Slicer - Main Entry Point
=================================================

A comprehensive, high-performance 5-axis FDM slicer with multi-threading capabilities
and Fractal Cortex-inspired multidirectional slicing.

Usage:
    python main.py                    # Launch GUI
    python main.py --cli model.stl    # Command line mode
    python main.py --test             # Run tests
    python main.py --benchmark        # Performance benchmark
"""

import sys
import os
import argparse
from pathlib import Path

# Add src directory to Python path
src_path = Path(__file__).parent / "src"
sys.path.insert(0, str(src_path))

def main():
    """Main entry point for the Advanced 5-Axis Python Slicer."""
    parser = argparse.ArgumentParser(
        description="Advanced 5-Axis Python Slicer",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )

    parser.add_argument(
        "--cli",
        metavar="FILE",
        help="Run in command line mode with specified STL file"
    )
    parser.add_argument(
        "--test",
        action="store_true",
        help="Run comprehensive tests"
    )
    parser.add_argument(
        "--benchmark",
        action="store_true",
        help="Run performance benchmarks"
    )
    parser.add_argument(
        "--mode",
        choices=["3axis", "3plus2", "5axis"],
        default="3axis",
        help="Slicing mode (default: 3axis)"
    )
    parser.add_argument(
        "--layer-height",
        type=float,
        default=0.2,
        help="Layer height in mm (default: 0.2)"
    )
    parser.add_argument(
        "--output", "-o",
        help="Output G-code file path"
    )

    args = parser.parse_args()

    # Command line mode
    if args.cli:
        from core.slicer_core import slice_model_cli
        slice_model_cli(args.cli, args.mode, args.layer_height, args.output)
        return

    # Test mode
    if args.test:
        from tests.run_all_tests import run_comprehensive_tests
        run_comprehensive_tests()
        return

    # Benchmark mode
    if args.benchmark:
        from examples.performance_benchmark import run_benchmarks
        run_benchmarks()
        return

    # Default: Launch GUI
    launch_gui()

def launch_gui():
    """Launch the clean GUI application."""
    try:
        from gui.clean_slicer_gui import Clean5AxisSlicerGUI
        from PyQt6.QtWidgets import QApplication

        app = QApplication(sys.argv)
        window = Clean5AxisSlicerGUI()
        sys.exit(app.exec())

    except ImportError as e:
        print(f"Error importing GUI components: {e}")
        print("Please install required dependencies:")
        print("pip install -r requirements.txt")
        sys.exit(1)
    except Exception as e:
        # Check if this is a graphics crash (common exit code -1073740791)
        error_msg = str(e)
        print(f"Error launching GUI: {error_msg}")

        # Suggest safe mode for graphics issues
        if "graphics" in error_msg.lower() or "display" in error_msg.lower():
            print()
            print("This appears to be a graphics driver issue.")
            print("Try launching in safe mode:")
            print("  python launch_safe_gui.py")
            print("  or")
            print("  run_guaranteed_safe.bat")
        else:
            print("Try running with --cli mode for command line operation")
        sys.exit(1)

if __name__ == "__main__":
    main()