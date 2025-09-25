#!/usr/bin/env python3
"""
Setup script for Advanced 5-Axis Python Slicer
==============================================

Installs dependencies and verifies the installation.
"""

import subprocess
import sys
from pathlib import Path

def install_requirements():
    """Install all required dependencies."""
    requirements_file = Path(__file__).parent / "requirements.txt"

    if not requirements_file.exists():
        print("❌ requirements.txt not found!")
        return False

    try:
        print("Installing dependencies from requirements.txt...")
        subprocess.check_call([
            sys.executable, "-m", "pip", "install", "-r", str(requirements_file)
        ])
        print("✅ Dependencies installed successfully!")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Failed to install dependencies: {e}")
        return False

def verify_installation():
    """Verify that all critical modules can be imported."""
    print("\nVerifying installation...")

    required_modules = [
        "numpy",
        "trimesh",
        "PyQt6",
        "pyvista",
        "shapely",
        "scipy",
        "matplotlib"
    ]

    failed_imports = []

    for module in required_modules:
        try:
            __import__(module)
            print(f"✅ {module}")
        except ImportError:
            print(f"❌ {module}")
            failed_imports.append(module)

    if failed_imports:
        print(f"\n❌ Failed to import: {', '.join(failed_imports)}")
        print("Try running: pip install " + " ".join(failed_imports))
        return False
    else:
        print("\n✅ All required modules are available!")
        return True

def main():
    """Main setup function."""
    print("=" * 60)
    print("Advanced 5-Axis Python Slicer - Setup")
    print("=" * 60)

    # Install dependencies
    if not install_requirements():
        print("\n❌ Setup failed during dependency installation")
        sys.exit(1)

    # Verify installation
    if not verify_installation():
        print("\n❌ Setup failed during verification")
        sys.exit(1)

    print("\n" + "=" * 60)
    print("🎉 Setup completed successfully!")
    print("=" * 60)
    print("\nYou can now run the slicer:")
    print("  python main.py                    # Launch GUI")
    print("  python main.py --test             # Run tests")
    print("  python main.py --benchmark        # Performance benchmark")
    print("  python main.py --cli model.stl    # Command line mode")

if __name__ == "__main__":
    main()