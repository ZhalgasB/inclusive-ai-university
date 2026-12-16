"""Compare two complete ratings and average their per-text scores."""

import argparse
import csv
import warnings
from collections import Counter, defaultdict
from pathlib import Path
from random import Random
from statistics import mean, stdev

from benchmark import passes_limits, score_item, validate_limits, write_csv
from build_pilot_dataset import ROOT, comparison_tables, load_pilot, save_tables
from data_io import guard_outputs, read_json
from pilot_stats import mean_ci
from plot_pilot import save_plot


EXPORTS = (
    "agreement.csv", "summary.csv", "item_metrics.csv", "paired_comparison.csv",
    "leave_one_out.csv", "image_sign_test.csv", "strict.png", "partial.png",
)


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


def parse_score(raw, field, key, path):
    allowed = (0, 1) if field == "critical" else (0, 0.5, 1)
    try:
        score = float(raw.strip().replace(",", "."))
    except ValueError as exc:
        raise ValueError(f"{path.name}: invalid {field} in {key}") from exc
    if score not in allowed:
        raise ValueError(f"{path.name}: fill {field} in {key} with {allowed}")
    return score


def read_answers(path, template):
    """Match by ID, not row order. Accept Excel's semicolon and decimal comma."""
    expected = {r["id"]: r for r in template}
    answers = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        delimiter = ";" if ";" in stream.readline() else ","
        stream.seek(0)
        reader = csv.DictReader(stream, delimiter=delimiter, strict=True)
        header = reader.fieldnames
        if not header:
            raise ValueError(f"{path.name}: missing CSV header")
        if len(header) != len(set(header)):
            raise ValueError(f"{path.name}: duplicate CSV columns")
        if set(header) != set(template[0]):
            raise ValueError(f"{path.name}: unexpected CSV columns")
        for row in reader:
            key = row["id"]
            original = expected.pop(key, None)
            if not original:
                raise ValueError(f"{path.name}: duplicate or unknown ID {key}")
            if None in row or None in row.values():
                raise ValueError(f"{path.name}: wrong columns in {key}")
            for field in ("media", "text", "fact"):
                if row[field] != original[field]:
                    raise ValueError(f"{path.name}: changed {field} in {key}")
            answers[key] = parse_score(row["score"], "score", key, path)
            if original["critical"] == "":
                flag = key.split("-")[0] + "-C"
                answers[flag] = parse_score(row["critical"], "critical", key, path)
            elif row["critical"] != "-":
                raise ValueError(f"{path.name}: unexpected critical flag in {key}")
    if expected:
        raise ValueError(f"{path.name}: missing {len(expected)} rows")
    return answers


def agreement(a, b):
    """Unweighted Cohen's kappa is undefined if chance agreement is 100%."""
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


def rated_item(base, code, first, second, mode):
    """Apply the scale separately: 1 and 0.5 give 50% strict and 75% partial."""
    total = base["total_facts"]
    points = []
    for answers in (first, second):
        votes = [answers[f"{code}-{i}"] for i in range(1, total + 1)]
        points.append(votes.count(1) if mode == "strict" else sum(votes))
    flags = [bool(r[code + "-C"]) for r in (first, second)]
    if base["status"] == "failed" and (any(points) or any(flags)):
        raise ValueError(f"{code}: failed generations cannot have credit or critical flags")

    item = dict(base, text_id=code)
    del item["critical_error"]
    item["critical_1"], item["critical_2"] = flags
    item["quality_1_pct"] = 100 * points[0] / total
    item["quality_2_pct"] = 100 * points[1] / total
    item["correct_facts"] = sum(points) / 2
    item["quality_pct"] = 100 * item["correct_facts"] / total
    return item


def review_summary(items, config):
    groups = defaultdict(list)
    for item in items:
        groups[item["track"], item["condition"]].append(item)

    summary = []
    for (track, condition), group in groups.items():
        values = [r["quality_pct"] for r in group]
        low, high = mean_ci(values)
        n = len(group)
        failures = 100 * sum(r["status"] == "failed" for r in group) / n
        first = sum(r["critical_1"] for r in group)
        second = sum(r["critical_2"] for r in group)
        both = sum(r["critical_1"] and r["critical_2"] for r in group)
        summary.append(dict(
            track=track, condition=condition, n=n,
            mean_quality_pct=mean(values), sd_quality_pct=stdev(values),
            q_ci95_low=low, q_ci95_high=high,
            critical_1=first, critical_2=second, critical_both=both,
            guardrails_pass_1=passes_limits(100 * first / n, failures, config),
            guardrails_pass_2=passes_limits(100 * second / n, failures, config),
        ))
    return summary


def score(texts, folder, out=None):
    out = out or folder
    with guard_outputs(out, EXPORTS):
        if texts is None:
            texts = blind_texts(load_pilot()[0])
        template = form(texts)
        first = read_answers(folder / "rater_1.csv", template)
        second = read_answers(folder / "rater_2.csv", template)
        if first == second:
            warnings.warn("Identical ratings: check that the two files are distinct.", stacklevel=2)
        out.mkdir(parents=True, exist_ok=True)
        save_agreement(first, second, out / "agreement.csv")
        config = read_json(ROOT / "configs/pilot.json")
        validate_limits(config)

        # WER and generation time are the same for both reviewers and both scales.
        ordered = sorted(texts, key=lambda k: (texts[k]["item_id"], texts[k]["condition"]))
        base = {k: score_item(texts[k], config["dataset_type"]) for k in ordered}
        combined = defaultdict(list)
        for mode in ("strict", "partial"):
            items = [rated_item(row, k, first, second, mode) for k, row in base.items()]
            tables = comparison_tables(items)
            tables.update(item_metrics=items, summary=review_summary(items, config))
            save_plot(tables["paired_comparison"], out / f"{mode}.png", mode)
            for name, records in tables.items():
                combined[name].extend(dict(mode=mode, **r) for r in records)
        save_tables(out, combined)
    print(f"Reviewed scores: {out.name}/summary.csv")


def reproduce_review(rows):
    score(blind_texts(rows), ROOT / "data/pilot", ROOT / "results/review")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["prepare", "score"])
    parser.add_argument("--folder", type=Path, default=ROOT / "review")
    args = parser.parse_args()
    try:
        if args.action == "prepare":
            prepare(blind_texts(load_pilot()[0]), args.folder)
        else:
            score(None, args.folder)
    except (OSError, ValueError, KeyError, TypeError, csv.Error) as error:
        parser.exit(1, f"Review error: {error}\n")
