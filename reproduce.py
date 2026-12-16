"""Rebuild the pilot and the two-reviewer analysis from saved inputs."""

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

import build_pilot_dataset as pilot
import plot_pilot
import review
from data_io import guard_outputs


def main():
    # A failed pilot must not leave an older review or plot looking current.
    with guard_outputs(ROOT / "results/review", review.EXPORTS), guard_outputs(
        ROOT / "reports/figures", ["pilot_quality.png"]
    ):
        rows = pilot.main()
        plot_pilot.main()
        review.reproduce_review(rows)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, csv.Error) as error:
        sys.exit(f"Reproduction failed: {error}")
