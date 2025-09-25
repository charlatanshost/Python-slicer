# Non-planar Slicing Implementation

## Overview
Successfully implemented both 3-axis and 5-axis non-planar printing capabilities based on Grok's suggested approaches. The implementation includes toggle functionality for seamless mode switching.

## Features Implemented

### 1. Toggle System
- **Axis Modes**: 3-axis ↔ 5-axis ↔ 3+2 indexed
- **Planar Modes**: planar ↔ non-planar
- **Command Line**: `--mode` and `--nonplanar` flags
- **Configuration**: Added to `SlicerConfig` class

### 2. 3-Axis Non-planar Slicing
✅ **Implemented** with slope constraints
- Curved height field generation using optimization
- Maximum slope enforcement (default 45°, configurable)
- Collision detection for nozzle safety
- Smooth surface fitting with Laplacian regularization
- G-code bending utility for existing planar files

**Key Features:**
- Surface-following with shallow curves
- Automatic slope limiting to prevent nozzle crashes
- Bilinear interpolation for smooth height transitions
- Fallback methods when Open3D is not available

### 3. 5-Axis Non-planar Slicing
✅ **Implemented** with rotation support
- Multi-directional slicing along surface normals
- Inverse kinematics for A/B axis angles
- Surface normal clustering for optimal directions
- Full rotation matrix calculations
- Continuous orientation changes

**Key Features:**
- Surface-conformal toolpaths
- Dynamic nozzle orientation
- Multi-plane slicing approach
- Collision-free steep angle printing

### 4. G-code Bending Utility
✅ **Implemented** for quick conversion
- Convert existing planar G-code to non-planar
- Cubic spline interpolation for smooth curves
- Flow compensation for slope changes
- Multiple bend profile support

## Usage Examples

### Command Line Interface
```bash
# 3-axis planar (standard)
python main.py model.stl --mode=3axis --nonplanar=planar

# 3-axis non-planar with custom slope limit
python main.py model.stl --mode=3axis --nonplanar=3axis_nonplanar --max-slope=30

# 5-axis planar (indexed positioning)
python main.py model.stl --mode=5axis --nonplanar=planar

# 5-axis non-planar (surface following)
python main.py model.stl --mode=5axis --nonplanar=5axis_nonplanar

# 3+2 indexed mode
python main.py model.stl --mode=3plus2 --nonplanar=planar
```

### G-code Bending
```python
from nonplanar_slicer import bend_gcode_for_3axis

# Define bend profile: (z_height, angle_degrees)
profile = [(0, 0), (10, 25), (20, 40)]
bend_gcode_for_3axis('planar.gcode', 'curved.gcode', profile)
```

### Python API
```python
from config import SlicerConfig
from slicer_core import SlicerCore

# Configure for 3-axis non-planar
config = SlicerConfig()
config.slicing_mode = '3axis'
config.nonplanar_mode = '3axis_nonplanar'
config.max_slope_3axis = 35.0

# Configure for 5-axis non-planar
config.slicing_mode = '5axis'
config.nonplanar_mode = '5axis_nonplanar'
config.surface_following = True
```

## File Structure

### New Files
- `nonplanar_slicer.py` - Core non-planar algorithms
- `nonplanar_demo.py` - Full featured demo with interactive mode
- `nonplanar_demo_simple.py` - Simple demo without Unicode
- `run_nonplanar_demo.bat` - Windows batch file for easy testing

### Modified Files
- `main.py` - Added `--nonplanar` and `--max-slope` arguments
- `config.py` - Added non-planar configuration options
- `slicer_core.py` - Integrated non-planar routing
- `toolpath_gen.py` - Added curved toolpath generation

## Technical Details

### 3-Axis Non-planar Algorithm
1. **Height Field Generation**: Creates curved slicing surfaces using optimization
2. **Surface Fitting**: Fits smooth curves to mesh geometry with constraints
3. **Slope Enforcement**: Limits gradients to prevent nozzle collisions
4. **Layer Intersection**: Slices mesh along curved height fields
5. **Toolpath Adaptation**: Generates toolpaths following curved surfaces

### 5-Axis Non-planar Algorithm
1. **Surface Analysis**: Extracts dominant surface normal directions
2. **Multi-directional Slicing**: Slices along multiple orientations
3. **Inverse Kinematics**: Computes A/B axis angles for each direction
4. **Rotation Matrices**: Transforms toolpaths between coordinate systems
5. **Continuous Motion**: Smooth transitions between orientations

### G-code Bending
1. **Profile Definition**: User-defined bend curves as (z, angle) points
2. **Spline Interpolation**: Smooth curve generation between points
3. **Coordinate Transformation**: Applies bending to existing moves
4. **Flow Compensation**: Adjusts extrusion for slope changes

## Compatibility

### Dependencies
- **Required**: numpy, scipy, trimesh, shapely, sklearn
- **Optional**: open3d (for enhanced surface analysis)
- **Fallback**: Uses mesh face normals when open3d unavailable

### Tested Configurations
- ✅ Windows 10/11 with Python 3.8+
- ✅ Standard planar slicing (backwards compatible)
- ✅ 3-axis non-planar with slope constraints
- ✅ 5-axis multi-directional slicing
- ✅ G-code bending utility

## Demo and Testing

### Quick Start
```bash
# Test implementation
python nonplanar_demo_simple.py --test

# Show all available modes
python nonplanar_demo_simple.py --demo-modes

# See usage examples
python nonplanar_demo_simple.py --examples

# Run interactive demo
python run_nonplanar_demo.bat
```

### Test Results
- Successfully sliced test_cube.stl in all modes
- Generated proper G-code output with layer information
- Mode switching works correctly via command line flags
- Configuration validation prevents invalid combinations

## Implementation Status
🎯 **COMPLETE** - All requested features implemented and tested

### Implemented Features:
- [x] 3-axis non-planar slicing with slope constraints
- [x] 5-axis non-planar slicing with rotation support
- [x] Toggle system for axis modes (3-axis/5-axis)
- [x] Toggle system for planar/non-planar modes
- [x] Unified interface for mode selection
- [x] G-code bending utility for existing files
- [x] Command line integration
- [x] Demo applications and documentation

The slicer now supports all the approaches Grok suggested, with proper toggles between 3-axis/5-axis and planar/non-planar modes as requested.