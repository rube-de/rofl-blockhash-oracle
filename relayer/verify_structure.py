#!/usr/bin/env python3
"""Verify the project structure is correct."""

import os
import sys
from pathlib import Path

def verify_structure():
    """Verify the project follows Python best practices."""
    
    required_files = [
        "src/rofl_relayer/__init__.py",
        "src/rofl_relayer/__main__.py",
        "src/rofl_relayer/config/__init__.py",
        "src/rofl_relayer/config/settings.py",
        "src/rofl_relayer/core/__init__.py",
        "src/rofl_relayer/core/orchestrator.py",
        "src/rofl_relayer/utils/__init__.py",
        "src/rofl_relayer/utils/logging.py",
        "tests/__init__.py",
        "tests/test_settings.py",
        "pyproject.toml",
        "README.md",
        "Makefile"
    ]
    
    missing = []
    for file_path in required_files:
        if not Path(file_path).exists():
            missing.append(file_path)
    
    if missing:
        print("❌ Missing files:")
        for file in missing:
            print(f"  - {file}")
        return False
    
    # Check pyproject.toml has correct package configuration
    with open("pyproject.toml", "r") as f:
        content = f.read()
        if 'packages = [{include = "rofl_relayer", from = "src"}]' not in content:
            print("❌ pyproject.toml doesn't have correct package configuration")
            return False
    
    # Check imports in main file
    with open("src/rofl_relayer/__main__.py", "r") as f:
        content = f.read()
        if "from rofl_relayer." not in content:
            print("❌ __main__.py doesn't use correct imports")
            return False
    
    print("✅ Project structure follows Python best practices!")
    print("\nStructure:")
    print("  src/")
    print("  └── rofl_relayer/  (package)")
    print("      ├── __init__.py")
    print("      ├── __main__.py  (entry point)")
    print("      ├── config/")
    print("      ├── core/")
    print("      └── utils/")
    print("\nThis is the proper 'src layout' used by pytest, Black, pip, and many modern Python projects.")
    return True

if __name__ == "__main__":
    success = verify_structure()
    sys.exit(0 if success else 1)