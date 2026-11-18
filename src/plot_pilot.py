"""Plot paired, descriptive Q scores for the saved real-media archival pilot."""

import csv
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]


def main():
    with (ROOT / "results/pilot/paired_comparison.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.6), sharey=True)
    colors = {"audio": "#0072B2", "image": "#D55E00"}
    for ax, track, title in zip(axes, ("audio", "image"),
                               ("Audio: source transcript ceiling", "Images: published textbook alt text")):
        selected = [r for r in rows if r["track"] == track]
        x = range(1, len(selected) + 1)
        a = [float(r["published_quality_pct"]) for r in selected]
        b = [float(r["ai_quality_pct"]) for r in selected]
        ax.plot(x, a, "s--", color="#555555", markersize=6, label="Published text")
        ax.plot(x, b, "o-", color=colors[track], markersize=5, label="Unedited AI")
        ax.set(title=title, xlabel="Material ID (within task)", ylim=(-5, 105), xticks=list(x))
        ax.grid(axis="y", alpha=.2)
        ax.spines[["top", "right"]].set_visible(False)
        ax.legend(frameon=False, loc="lower left" if track == "audio" else "center right")
    axes[0].set_ylabel("Key facts preserved, Q (%)")
    fig.suptitle("Real-media archival pilot: ten materials per task", weight="bold", y=.98)
    fig.text(.5, .02, "Provisional assistant ratings. Published audio text is the reference itself. No human timing comparison.",
             ha="center", fontsize=9)
    fig.tight_layout(rect=(0, .055, 1, .92))
    out = ROOT / "reports/figures"
    out.mkdir(exist_ok=True)
    fig.savefig(out / "pilot_quality.png", dpi=300)
    fig.savefig(out / "pilot_quality.pdf")
    plt.close(fig)


if __name__ == "__main__":
    main()
