"""Expose the six Lumen commands at the course repository root."""

from pathlib import Path
import runpy
import sys


def main():
    # Forward the arguments unchanged. Relative input paths use the caller's cwd.
    app = Path(__file__).resolve().parent / "Experiment2"
    sys.path.insert(0, str(app))
    runpy.run_path(str(app / "main.py"), run_name="__main__")


if __name__ == "__main__":
    main()
