import sys
from pathlib import Path

# Make the project root importable (main.py, pipeline.py, ... live there).
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
