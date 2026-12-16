"""Compare two scores for each material. A ring around a diamond means a tie."""

import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from data_io import guard_outputs

ROOT = Path(__file__).resolve().parents[1]


def plot_pairs(rows):
    expected = {(track, f"{track}_{i:02}") for track in ("audio", "image") for i in range(1, 11)}
    if len(rows) != len(expected) or {(r["track"], r["item_id"]) for r in rows} != expected:
        raise ValueError("Expected one pair for each of the 20 materials.")
    for row in rows:
        for field in ("published_quality_pct", "ai_quality_pct"):
            if not 0 <= float(row[field]) <= 100:
                raise ValueError(f"Invalid {field} for {row['item_id']}")
    fig, axes = plt.subplots(1, 2, figsize=(10, 5.7), sharex=True)
    panels = [
        ("audio", "Audio", "Reference transcript", "Whisper base.en"),
        ("image", "Images", "Published alt text", "BLIP base"),
    ]
    for ax, (track, title, baseline, model) in zip(axes, panels):
        data = sorted((r for r in rows if r["track"] == track), key=lambda r: r["item_id"])
        labels = [track[0].upper() + r["item_id"].split("_")[-1] for r in data]
        y = range(len(data))
        source = [float(r["published_quality_pct"]) for r in data]
        predicted = [float(r["ai_quality_pct"]) for r in data]
        ax.hlines(y, source, predicted, color="#95a3b2", linewidth=2)
        ax.plot(source, y, "o", ms=13, mfc="white", mec="#156494", mew=2, label=baseline)
        ax.plot(predicted, y, "D", ms=6, color="#bd4707", label=model)
        ax.set_yticks(y, labels)
        ax.set_ylim(len(data) - 0.5, -0.5)
        ax.set_xticks([0, 25, 50, 75, 100])
        ax.set_xlim(-5, 105)
        ax.set_title(title, fontsize=15, weight="bold", pad=36)
        ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1), ncol=2, frameon=False,
                  fontsize=11, columnspacing=1, handletextpad=0.4)
        ax.grid(axis="x", color="#e1e6eb")
        ax.set_axisbelow(True)
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0, labelsize=12)
    fig.supxlabel("Key facts preserved per item, Q (%)", fontsize=13, y=0.04)
    fig.subplots_adjust(left=0.07, right=0.98, wspace=0.2, top=0.84, bottom=0.15)
    return fig


def save_plot(pairs, path, mode=None):
    fig = plot_pairs(pairs)
    if mode:
        label = "Strict scoring" if mode == "strict" else "Partial credit"
        fig.supxlabel(f"{label}: key facts preserved per item, Q (%)", fontsize=13, y=0.04)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        fig.savefig(path, dpi=300, metadata={"Software": None})
    finally:
        plt.close(fig)


def main():
    output = ROOT / "reports/figures/pilot_quality.png"
    with guard_outputs(output.parent, [output.name]):
        with (ROOT / "results/pilot/paired_comparison.csv").open(newline="", encoding="utf-8") as stream:
            save_plot(list(csv.DictReader(stream, strict=True)), output)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, TypeError, KeyError, csv.Error) as error:
        raise SystemExit(f"Plot error: {error}")
