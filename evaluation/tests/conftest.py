import sys
from pathlib import Path


EVALUATION_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = EVALUATION_DIR / "src"

sys.path.insert(0, str(SRC_DIR))