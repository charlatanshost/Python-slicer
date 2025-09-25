# Clean 5-Axis Slicer GUI - Controls Guide

## Interface Layout

### Left Panel - Control Panel (350px)

**Model Section**
- **LOAD 3D MODEL** (Blue Button) - Load STL, OBJ, or 3MF files
- **Model Info Display** - Shows vertices, faces, and model dimensions

**Slicing Mode Section**
- **○ 3-Axis (Traditional)** - Standard horizontal layer slicing
- **○ 3+2 Indexed** - Fixed rotary positions for complex geometries
- **○ 5-Axis Continuous** - Full multi-directional printing

**Print Settings Section**
- **Layer Height** - 0.05-1.0mm (default: 0.2mm)
- **Line Width** - 0.1-2.0mm (default: 0.4mm)
- **Print Speed** - 10-300mm/s (default: 60mm/s)
- **Infill Density** - 0-100% (default: 20%)

**5-Axis Settings Section**
- **Non-planar Mode** - Dropdown: Planar Only / 3-Axis Non-planar / 5-Axis Non-planar
- **☑ Enable Collision Avoidance** - Prevent tool collisions
- **☐ Adaptive Layer Heights** - Variable layer thickness

**Machine Configuration Section**
- **Machine Type** - Dropdown: Trunnion Table / Nutating Head / Fork Head
- **Build Volume** - X/Y/Z dimensions in mm (default: 250×210×210)

**Slicing Action**
- **START SLICING** (Large Green Button) - Begin the slicing process
- **Progress Bar** - Shows slicing progress (appears during operation)

### Right Panel - 3D Viewer & Log

**3D Model Viewer (75%)**
- Real-time 3D visualization with PyVista
- Mouse controls: Rotate (left drag), Pan (right drag), Zoom (wheel)
- Displays loaded models with edges and proper lighting

**Process Log (25%)**
- Timestamped messages showing:
  - Model loading status
  - Slicing mode changes
  - Slicing progress
  - Error messages
  - G-code generation status

### Status Bar (Bottom)

- **Status Label** - Current operation status
- **Mode Indicator** - Shows active slicing mode (3-Axis/3+2/5-Axis)

## Workflow

1. **Load Model** - Click "LOAD 3D MODEL" and select your 3D file
2. **Select Mode** - Choose 3-Axis, 3+2, or 5-Axis slicing
3. **Configure Settings** - Adjust layer height, speeds, infill, etc.
4. **Set 5-Axis Options** - Enable non-planar mode, collision avoidance
5. **Configure Machine** - Set machine type and build volume
6. **Start Slicing** - Click "START SLICING" and monitor progress
7. **Review Results** - Check log for completion and G-code location

## Visual Feedback

- **High Contrast Colors** - Black text on white/light backgrounds
- **Bold Fonts** - All labels and buttons use bold, readable fonts
- **Color Coding** - Blue for primary actions, green for slicing
- **Clear Borders** - All controls have visible borders and spacing
- **Status Updates** - Real-time feedback in log and status bar

## Keyboard Shortcuts

- **Ctrl+O** - Load model (via menu)
- **Alt+F4** - Exit application

The interface is designed for optimal workflow efficiency with all essential 5-axis controls visible and accessible without tabs or hidden menus.