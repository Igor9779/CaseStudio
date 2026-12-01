"""Use published datasets and the existing Phase 2C.3B fixture builders."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/"tests/frame_geometry_python"))
from frame_fixtures import archived_plan, candidate, inputs, read
