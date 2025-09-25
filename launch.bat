@echo off
setlocal enabledelayedexpansion
title Advanced 5-Axis Python Slicer - Launcher
chcp 65001 >nul

cd /d "C:\Users\Daniel\Documents\Python slicer"

echo.
echo ========================================
echo Advanced 5-Axis Python Slicer
echo ========================================
echo.
echo Select launch mode:
echo.
echo 1. Clean GUI (Recommended - Streamlined 5-axis interface)
echo 2. Comprehensive GUI (Full-featured with all options)
echo 3. Tkinter GUI (Lightweight alternative)
echo 4. Command Line Interface
echo 5. Exit
echo.
set /p choice="Enter your choice (1-5): "

if "%choice%"=="1" (
    echo.
    echo Starting Clean 5-Axis GUI...
    "C:\Users\Daniel\AppData\Local\Programs\Python\Python313\python.exe" main.py
    goto end
)

if "%choice%"=="2" (
    echo.
    echo Starting Comprehensive GUI with all features...
    "C:\Users\Daniel\AppData\Local\Programs\Python\Python313\python.exe" launch_comprehensive_gui.py
    goto end
)

if "%choice%"=="3" (
    echo.
    echo Starting Tkinter GUI...
    "C:\Users\Daniel\AppData\Local\Programs\Python\Python313\python.exe" launch_tkinter_gui.py
    goto end
)

if "%choice%"=="4" (
    echo.
    echo Command Line Interface
    echo Usage: python main.py --cli input.stl --mode [3axis/3plus2/5axis] --output output.gcode
    echo.
    echo Example:
    echo python main.py --cli model.stl --mode 5axis --layer-height 0.2 --output result.gcode
    echo.
    pause
    goto end
)

if "%choice%"=="5" (
    goto end
)

echo Invalid choice. Please select 1-5.
pause
goto start

:end
echo.
echo Session ended.