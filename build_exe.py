#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build HunCrystal executable using PyInstaller."""

import subprocess
import sys
import os
from pathlib import Path


def main():
    """Run PyInstaller build."""
    root = Path(__file__).resolve().parent
    spec_file = root / "huncrystal.spec"
    
    if not spec_file.exists():
        print("Error: huncrystal.spec not found")
        sys.exit(1)
    
    # Clean previous build
    dist_dir = root / "dist"
    build_dir = root / "build"
    
    print("Building HunCrystal executable...")
    print(f"Spec file: {spec_file}")
    print(f"Output: {dist_dir / 'huncrystal'}")
    print()
    
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--clean",
        "--noconfirm",
        str(spec_file),
    ]
    
    result = subprocess.run(cmd, cwd=str(root))
    
    if result.returncode == 0:
        exe_path = dist_dir / "huncrystal" / "huncrystal.exe"
        if exe_path.exists():
            size_mb = exe_path.stat().st_size / (1024 * 1024)
            print(f"\nBuild successful!")
            print(f"Executable: {exe_path}")
            print(f"Size: {size_mb:.1f} MB")
        else:
            print("\nBuild completed but exe not found at expected path.")
    else:
        print(f"\nBuild failed with exit code {result.returncode}")
        sys.exit(1)


if __name__ == "__main__":
    main()
