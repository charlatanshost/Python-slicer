#!/usr/bin/env python3
"""
Quick test of all slicing modes to verify they work
"""

import subprocess
import sys
import time
from pathlib import Path

def test_mode(mode, nonplanar, max_slope=None, timeout=10):
    """Test a specific slicing mode"""
    cmd = [
        sys.executable, "main.py", "test_cube.stl",
        "--mode", mode,
        "--nonplanar", nonplanar,
        "-o", f"test_{mode}_{nonplanar}.gcode"
    ]

    if max_slope and nonplanar == "3axis_nonplanar":
        cmd.extend(["--max-slope", str(max_slope)])

    print(f"Testing {mode} + {nonplanar}... ", end="", flush=True)

    try:
        start_time = time.time()
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        end_time = time.time()

        if result.returncode == 0:
            print(f"OK ({end_time - start_time:.1f}s)")
            return True
        else:
            print(f"FAIL - Return code: {result.returncode}")
            if result.stderr:
                print(f"  Error: {result.stderr[:100]}...")
            return False

    except subprocess.TimeoutExpired:
        print(f"TIMEOUT (>{timeout}s)")
        return False
    except Exception as e:
        print(f"ERROR - {e}")
        return False

def main():
    """Test all combinations"""
    print("Quick Mode Test")
    print("=" * 30)

    # Test combinations - start with fastest
    test_cases = [
        ("3axis", "planar"),
        ("5axis", "planar"),
        ("3plus2", "planar"),
        ("5axis", "5axis_nonplanar"),
        ("3axis", "3axis_nonplanar", 45)  # This one might be slow
    ]

    passed = 0
    total = len(test_cases)

    for test_case in test_cases:
        if len(test_case) == 3:
            mode, nonplanar, max_slope = test_case
            if test_mode(mode, nonplanar, max_slope, timeout=20):  # Longer timeout for 3axis nonplanar
                passed += 1
        else:
            mode, nonplanar = test_case
            if test_mode(mode, nonplanar):
                passed += 1

    print(f"\nResults: {passed}/{total} modes working")

    if passed == total:
        print("SUCCESS - All modes operational!")
    else:
        print("PARTIAL - Some modes have issues")

    # Cleanup test files
    test_files = Path(".").glob("test_*_*.gcode")
    for f in test_files:
        try:
            f.unlink()
        except:
            pass

    return passed == total

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)