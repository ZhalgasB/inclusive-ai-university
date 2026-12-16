"""Rebuild the archived pilot from saved model outputs, without downloading weights."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
import build_pilot_dataset
import plot_pilot

LABELS = {
    ("audio", "manual"): "Published transcript",
    ("audio", "ai"): "Whisper base.en",
    ("image", "manual"): "Published alt text",
    ("image", "ai"): "BLIP base",
}


if __name__ == "__main__":
    groups = build_pilot_dataset.main()
    plot_pilot.main()
    for row in groups:
        name = LABELS[row["track"], row["condition"]]
        print(f"{name:20}  Q = {row['mean_quality_pct']:6.2f}%  "
              f"95% CI [{row['q_ci95_low']:.2f}, {row['q_ci95_high']:.2f}]  "
              f"Critical errors: {row['critical_errors']}/{row['n_attempts']}")
    print("Saved tables in results/pilot/ and chart in reports/figures/pilot_quality.png")
