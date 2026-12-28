"""Starts Photo Selector from a copy of this repository: python PhotoSelector.py"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from photo_selector.__main__ import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
