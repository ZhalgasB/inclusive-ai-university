"""Compare two complete ratings and average their per-text scores."""

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from random import Random
from statistics import mean, stdev

from benchmark import evaluate, write_csv
from build_pilot_dataset import ROOT, comparison_tables, load_pilot, save_tables
from pilot_stats import mean_ci
from plot_pilot import save_plot


def blind_texts(rows):
    shuffled = rows.copy()
    Random(42).shuffle(shuffled)
    return {f"T{i:02}": row for i, row in enumerate(shuffled, 1)}


def form(texts):
    records = []
    for code, row in texts.items():
        ext = ".wav" if row["track"] == "audio" else ".jpg"
        for i, fact in enumerate(row["reference_facts"], 1):
            records.append(dict(id=f"{code}-{i}", media=row["item_id"] + ext,
                                text=row["output_text"], fact=fact, score="",
                                critical="" if i == 1 else "-"))
    return records


def prepare(texts, folder):
    folder.mkdir(parents=True, exist_ok=False)
    for number in (1, 2):
        codes = list(texts)
        Random(42 + number).shuffle(codes)
        write_csv(folder / f"rater_{number}.csv", form({k: texts[k] for k in codes}))
    print(f"Give each rater one file from {folder} and access to the source media only.")


def read_answers(path, template):
    """Match by ID, not row order. Accept Excel's semicolon and decimal comma."""
    expected = {r["id"]: r for r in template}
    answers = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        delimiter = ";" if ";" in stream.readline() else ","
        stream.seek(0)
        for row in csv.DictReader(stream, delimiter=delimiter):
            key = row["id"]
            original = expected.pop(key, None)
            if not original:
                raise ValueError(f"{path.name}: duplicate or unknown ID {key}")
            if row.keys() != original.keys() or None in row.values():
                raise ValueError(f"{path.name}: wrong columns in {key}")
            for field, value in original.items():
                if value != "":
                    if value != row[field]:
                        raise ValueError(f"{path.name}: changed {field} in {key}")
                    continue
                raw = row[field].strip().replace(",", ".")
                allowed = (0, 1) if field == "critical" else (0, 0.5, 1)
                if not raw or float(raw) not in allowed:
                    raise ValueError(f"{path.name}: fill {field} in {key} with {allowed}")
                answer_id = key.split("-")[0] + "-C" if field == "critical" else key
                answers[answer_id] = float(raw)
    if expected:
        raise ValueError(f"{path.name}: missing {len(expected)} rows")
    return answers


def agreement(a, b):
    """Unweighted Cohen's kappa, before resolving any differences."""
    n = len(a)
    if not n or n != len(b):
        raise ValueError("Ratings must be nonempty and paired.")
    observed = sum(x == y for x, y in zip(a, b)) / n
    left, right = Counter(a), Counter(b)
    chance = sum(left[x] * right[x] for x in left) / n**2
    return dict(n=n, agreement_pct=100 * observed, expected_pct=100 * chance,
                kappa=(observed - chance) / (1 - chance) if chance < 1 else None)


def save_agreement(a, b, path):
    facts = [key for key in a if not key.endswith("-C")]
    flags = [key for key in a if key.endswith("-C")]
    first = [a[k] for k in facts]
    second = [b[k] for k in facts]
    metrics = [
        dict(scale="strict", **agreement([x == 1 for x in first], [x == 1 for x in second])),
        dict(scale="partial", **agreement(first, second)),
        dict(scale="critical", **agreement([a[k] for k in flags], [b[k] for k in flags])),
    ]
    write_csv(path, metrics)


def score(texts, folder, out=None):
    template = form(texts)
    raters = [read_answers(folder / f"rater_{i}.csv", template) for i in (1, 2)]
    out = out or folder
    out.mkdir(parents=True, exist_ok=True)
    save_agreement(*raters, out / "agreement.csv")

    config = json.loads((ROOT / "configs/pilot.json").read_text())
    codes = {(r["item_id"], r["condition"]): k for k, r in texts.items()}
    combined = defaultdict(list)
    for mode in ("strict", "partial"):
        # Apply the scale before averaging: 1 and 0.5 give 50% strict, 75% partial.
        per_rater = []
        checks = defaultdict(dict)
        for number, answers in enumerate(raters, 1):
            rows = []
            for code, row in texts.items():
                scores = [answers[f"{code}-{i}"] for i in range(1, len(row["reference_facts"]) + 1)]
                if mode == "strict":
                    scores = [int(s == 1) for s in scores]
                rows.append(dict(row, fact_scores=scores, critical_error=bool(answers[code + "-C"])))
            items, stats = evaluate(rows, dict(config, partial_credit=mode == "partial"))
            for group in stats:
                checks[group["track"], group["condition"]][f"guardrails_pass_{number}"] = group["guardrails_pass"]
            per_rater.append(items)

        items, groups = [], defaultdict(list)
        for a, b in zip(*per_rater, strict=True):
            item = dict(a, text_id=codes[a["item_id"], a["condition"]])
            item["critical_1"] = item.pop("critical_error")
            item["critical_2"] = b["critical_error"]
            item["quality_1_pct"], item["quality_2_pct"] = a["quality_pct"], b["quality_pct"]
            item["correct_facts"] = (a["correct_facts"] + b["correct_facts"]) / 2
            item["quality_pct"] = 100 * item["correct_facts"] / item["total_facts"]
            items.append(item)
            groups[item["track"], item["condition"]].append(item)

        summary = []
        for (track, condition), group in groups.items():
            values = [r["quality_pct"] for r in group]
            low, high = mean_ci(values)
            summary.append(dict(track=track, condition=condition, n=len(group),
                                mean_quality_pct=mean(values), sd_quality_pct=stdev(values),
                                q_ci95_low=low, q_ci95_high=high,
                                critical_1=sum(r["critical_1"] for r in group),
                                critical_2=sum(r["critical_2"] for r in group),
                                critical_both=sum(r["critical_1"] and r["critical_2"] for r in group),
                                **checks[track, condition]))
        tables = comparison_tables(items)
        save_plot(tables["paired_comparison"], out / f"{mode}.png", mode)
        tables.update(item_metrics=items, summary=summary)
        for name, records in tables.items():
            combined[name].extend(dict(mode=mode, **r) for r in records)
    save_tables(out, combined)
    print(f"Reviewed scores: {out / 'summary.csv'}")


def reproduce_review(rows):
    score(blind_texts(rows), ROOT / "data/pilot", ROOT / "results/review")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["prepare", "score"])
    parser.add_argument("--folder", type=Path, default=ROOT / "review")
    args = parser.parse_args()
    try:
        texts = blind_texts(load_pilot()[0])
        if args.action == "prepare":
            prepare(texts, args.folder)
        else:
            score(texts, args.folder)
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"Review error: {error}\n")
