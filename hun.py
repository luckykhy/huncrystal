"""HunCrystal - Portable Development Environment Manager."""
import sys
from pathlib import Path

# Ensure core package is importable
sys.path.insert(0, str(Path(__file__).resolve().parent))

from core.cli import main

if __name__ == "__main__":
    main()
