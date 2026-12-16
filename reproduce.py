"""Rebuild the original pilot and the two scoring variants from saved data."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
import build_pilot_dataset
import plot_pilot
from review import reproduce_review


if __name__ == "__main__":
    rows = build_pilot_dataset.main()
    plot_pilot.main()
    reproduce_review(rows)
