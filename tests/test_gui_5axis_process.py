#!/usr/bin/env python3
"""
Test the exact GUI process for 5-axis to find the crash
"""

import subprocess
import sys
import time
import threading

def test_gui_like_process():
    """Test the exact process the GUI uses"""
    print("Testing GUI-like process for 5-axis...")

    cmd = [
        sys.executable, "main.py",
        "test_cube.stl",
        "--mode", "5axis",
        "--nonplanar", "planar",
        "--layer-height", "0.2",
        "-o", "test_gui_5axis.gcode"
    ]

    print(f"Command: {' '.join(cmd)}")

    try:
        # Start process like GUI does
        process = subprocess.Popen(cmd, stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT, text=True,
                                 universal_newlines=True)

        print("Process started, monitoring output...")

        # Monitor like GUI does
        while process.poll() is None:
            try:
                line = process.stdout.readline()
                if line:
                    line = line.strip()
                    if line:
                        print(f"OUTPUT: {line}")
                        # Check for problematic output
                        if "error" in line.lower() or "traceback" in line.lower():
                            print(f"POTENTIAL ISSUE: {line}")

            except Exception as e:
                print(f"Error reading output: {e}")
                break

            time.sleep(0.1)  # Like GUI does

        # Get final result
        return_code = process.wait()
        print(f"Process finished with code: {return_code}")

        if return_code == 0:
            print("SUCCESS - Process completed normally")
            return True
        else:
            print("FAILED - Non-zero return code")
            return False

    except Exception as e:
        print(f"ERROR in process: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_5axis_nonplanar_process():
    """Test 5-axis non-planar process"""
    print("\nTesting 5-axis non-planar process...")

    cmd = [
        sys.executable, "main.py",
        "test_cube.stl",
        "--mode", "5axis",
        "--nonplanar", "5axis_nonplanar",
        "--layer-height", "0.2",
        "-o", "test_gui_5axis_nonplanar.gcode"
    ]

    try:
        process = subprocess.Popen(cmd, stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT, text=True,
                                 universal_newlines=True)

        output_lines = []
        while process.poll() is None:
            line = process.stdout.readline()
            if line:
                line = line.strip()
                if line:
                    output_lines.append(line)
                    print(f"OUTPUT: {line}")

        return_code = process.wait()
        print(f"Process finished with code: {return_code}")

        return return_code == 0

    except Exception as e:
        print(f"ERROR: {e}")
        return False

def main():
    """Run the tests"""
    print("GUI Process Simulation Test")
    print("=" * 40)

    success1 = test_gui_like_process()
    success2 = test_5axis_nonplanar_process()

    if success1 and success2:
        print("\nBoth processes work correctly")
        print("The crash might be in GUI event handling or display")
    else:
        print("\nFound process issues")

    # Cleanup
    import pathlib
    for f in pathlib.Path(".").glob("test_gui_*.gcode"):
        try:
            f.unlink()
        except:
            pass

if __name__ == "__main__":
    main()