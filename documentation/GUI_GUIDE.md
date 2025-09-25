# 5-Axis Slicer GUI Guide

## How to Launch the GUI

### Method 1: Double-click the batch file
1. Double-click `run_gui.bat` in the slicer folder
2. The GUI will open automatically

### Method 2: Command line
```bash
cd "C:\Users\Daniel\Documents\Python slicer"
python slicer_gui.py
```

### Method 3: PowerShell (use regular python.exe)
```powershell
cd "C:\Users\Daniel\Documents\Python slicer"
& "C:\Users\Daniel\AppData\Local\Programs\Python\Python313\python.exe" slicer_gui.py
```

## GUI Features

### Main Interface

#### **Slicing Tab**
- **Input Model**: Browse for STL/OBJ files
- **Model Info**: Displays mesh statistics (vertices, faces, size, volume)
- **Slicing Settings**:
  - **Mode**: 3-axis, 3+2, or 5-axis
  - **Layer Height**: Adjustable with presets (Fine/Normal/Fast)
- **Output**: Choose where to save G-code
- **Actions**:
  - **Create Test Models**: Generates cube, cylinder, sphere
  - **Slice Model**: Starts the slicing process
- **Progress Bar**: Shows slicing progress
- **Output Log**: Real-time slicing feedback

#### **Settings Tab**
Complete configuration for all slicer parameters:
- **Print Settings**: Temperatures, speeds
- **Material Settings**: Nozzle size, filament diameter
- **Perimeter Settings**: Shell count, overlap
- **Infill Settings**: Density, pattern, angle
- **5-Axis Settings**: Number of directions
- **Save/Load/Reset**: Manage your settings

#### **About Tab**
Help information and feature descriptions

## Quick Start Workflow

### 1. First Time Setup
1. Launch the GUI
2. Click **"Create Test Models"** to generate test files
3. The cube will be auto-selected

### 2. Basic Slicing
1. **Browse** to select your STL file (or use test models)
2. Choose **slicing mode**:
   - **3-axis**: Standard horizontal slicing
   - **3+2**: Support-free indexed printing
   - **5-axis**: Continuous multidirectional
3. Set **layer height** (or use presets)
4. Click **"Slice Model"**
5. Watch the progress and log output
6. When complete, choose to open the output folder

### 3. Advanced Configuration
1. Go to **Settings tab**
2. Adjust print parameters as needed
3. **Save Settings** to preserve your configuration
4. Return to **Slicing tab** to slice with new settings

## GUI Advantages

✅ **User-Friendly**: No command-line knowledge required
✅ **Visual Feedback**: See model info and slicing progress
✅ **Settings Management**: Save/load configurations
✅ **Integrated Workflow**: Everything in one interface
✅ **Error Handling**: Clear error messages and guidance
✅ **Quick Presets**: One-click layer height settings
✅ **Test Models**: Built-in test generation

## Tips for Best Results

### Model Selection
- Use the model info panel to verify your mesh is valid
- Look for "Watertight: Yes" for best results
- Check that model size fits your printer

### Slicing Mode Selection
- **3-axis**: Best for standard models, fastest slicing
- **3+2**: Great for overhangs, eliminates supports
- **5-axis**: Best surface quality, complex models

### Layer Height Guidelines
- **Fine (0.15mm)**: High detail, slow printing
- **Normal (0.2mm)**: Good balance of speed/quality
- **Fast (0.3mm)**: Quick prints, lower detail

### Settings Optimization
- Save different profiles for different materials
- Test settings on small models first
- Use the output log to diagnose issues

## Troubleshooting

### GUI Won't Start
- Make sure you're using `python.exe`, not `python3.13t.exe`
- Try the batch file: `run_gui.bat`
- Check that all dependencies are installed

### Slicing Fails
- Verify input file exists and is valid
- Check the output log for specific errors
- Try with test models first

### Settings Not Saving
- Check folder permissions
- Look for `slicer_settings.json` file creation
- Try running as administrator if needed

## File Management

The GUI creates these files:
- `slicer_settings.json`: Your saved settings
- `test_*.stl`: Generated test models
- `*.gcode`: Sliced output files

## Next Steps

After slicing:
1. **View G-code**: Load in NC Viewer, Repetier, etc.
2. **Verify toolpaths**: Check for correct layer structure
3. **Print test**: Start with test models
4. **Iterate**: Adjust settings based on results

The GUI makes 5-axis slicing accessible to everyone - no programming required!