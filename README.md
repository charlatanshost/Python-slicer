# Advanced 5-Axis Python Slicer

A comprehensive 5-axis FDM slicer with non-planar capabilities, professional GUI, and multi-directional slicing.

## Features

- **3-Axis Slicing**: Traditional horizontal layer slicing
- **3+2 Indexed**: Fixed rotary positions for enhanced geometry
- **5-Axis Continuous**: Full multi-directional printing
- **Non-Planar Functionality**: Curved layer generation for superior surface quality
- **Professional GUI**: PyQt6-based interface with real-time 3D visualization
- **Command Line Interface**: For automated workflows and batch processing

## Quick Start

### Option 1: Interactive Launcher
```bash
launch.bat
```
Choose from:
1. Clean GUI (Recommended - Streamlined 5-axis interface)
2. Comprehensive GUI (Full-featured with all options)
3. Tkinter GUI (Lightweight alternative)
4. Command Line Interface

### Option 2: Direct Clean GUI
```bash
run_advanced_gui.bat
```
or
```bash
python main.py
```

### Option 3: Full-Featured GUI
```bash
python launch_comprehensive_gui.py
```

### Option 4: Tkinter GUI
```bash
python launch_tkinter_gui.py
```

### Option 5: Command Line
```bash
python main.py --cli model.stl --mode 5axis --layer-height 0.2 --output result.gcode
```

## GUI Features

### Clean GUI (Recommended)
- **Streamlined Interface**: Essential 5-axis controls only
- **Professional Layout**: Optimized workflow design
- **3D Model Viewer**: Real-time visualization with PyVista
- **Essential Controls**: Layer height, speeds, infill, non-planar modes
- **Machine Configuration**: Build volume and machine type settings
- **Real-time Slicing**: Multi-threaded processing with progress feedback

### Comprehensive GUI (Advanced Users)
- Full-featured interface with all advanced options
- Complete settings panels and configuration options
- Advanced material profiles and printer management
- Extended debugging and analysis tools

### Tkinter GUI (Lightweight)
- Lightweight interface for older systems
- Compatible with basic hardware configurations
- Full slicing functionality via subprocess calls

## Non-Planar Modes

- **3-Axis Non-Planar**: Curved layers following surface geometry
- **5-Axis Non-Planar**: Multi-directional curved layers
- **Adaptive Layer Heights**: Dynamic layer optimization
- **Surface Following**: Advanced geometry analysis

## Project Structure

```
src/
├── config/          # Configuration management
├── core/            # Core slicing algorithms
├── engines/         # Specialized slicing engines
├── gui/             # User interfaces
├── kinematics/      # 5-axis machine kinematics
└── utils/           # Utility functions

Root files:
├── main.py                 # Main entry point
├── launch.bat             # Interactive launcher
├── run_advanced_gui.bat   # Direct PyQt6 launcher
└── launch_tkinter_gui.py  # Tkinter launcher
```

## Dependencies

```bash
pip install PyQt6 pyvista trimesh numpy matplotlib
```

Optional:
```bash
pip install open3d  # Enhanced surface analysis
```

## Usage Examples

### Basic 3-Axis Slicing
```bash
python main.py --cli model.stl --mode 3axis --layer-height 0.2 --output output.gcode
```

### Advanced 5-Axis Non-Planar
```bash
python main.py --cli model.stl --mode 5axis --layer-height 0.15 --output advanced.gcode
```

### GUI Workflow
1. Launch GUI: `run_advanced_gui.bat`
2. Load STL/OBJ model
3. Select slicing mode (3-axis/3+2/5-axis)
4. Configure non-planar settings
5. Start slicing
6. Preview results in 3D
7. Export G-code

## Status

✅ **Fully Functional**
- All slicing modes working (3-axis, 3+2, 5-axis)
- Non-planar processing operational (3-axis and 5-axis modes)
- Clean GUI interface with proper layout and visibility
- 3D graphics working with PyVista integration
- G-code generation complete
- Professional workflow optimized
- High contrast interface for excellent readability

## Quick Test

1. Launch GUI: `python main.py` or `run_advanced_gui.bat`
2. Load test model: `test_cube.stl` (included)
3. Select slicing mode and configure settings
4. Click "START SLICING" to process
5. View results in 3D viewer and process log

## Support

The project includes comprehensive error handling and fallback modes for maximum compatibility across different hardware configurations.