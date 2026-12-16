"""Prepare two blind forms, compare ratings, then score the agreed answers."""

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from random import Random

from benchmark import evaluate, write_csv
from build_pilot_dataset import ROOT, comparison_tables, load_pilot, save_tables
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
                    # Spreadsheet apps sometimes save 1.0 as 1.
                    actual = float(row[field].replace(",", ".")) if field in ("rater_1", "rater_2") else row[field]
                    if value != actual:
                        raise ValueError(f"{path.name}: changed {field} in {key}")
                    continue
                raw = row[field].strip().replace(",", ".")
                allowed = (0, 1) if field == "critical" or key.endswith("-C") else (0, 0.5, 1)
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
    return dict(n=n, agreement_pct=100 * observed,
                kappa=(observed - chance) / (1 - chance) if chance < 1 else None)


def save_agreement(texts, a, b, folder):
    facts = [r["id"] for r in form(texts)]
    flags = [code + "-C" for code in texts]
    first = [a[k] for k in facts]
    second = [b[k] for k in facts]
    metrics = [
        dict(scale="strict", **agreement([x == 1 for x in first], [x == 1 for x in second])),
        dict(scale="partial", **agreement(first, second)),
        dict(scale="critical", **agreement([a[k] for k in flags], [b[k] for k in flags])),
    ]
    write_csv(folder / "agreement.csv", metrics)


def compare(texts, folder):
    template = form(texts)
    a, b = [read_answers(folder / f"rater_{i}.csv", template) for i in (1, 2)]
    save_agreement(texts, a, b, folder)

    conflicts = []
    for key in sorted(a):
        if a[key] == b[key]:
            continue
        code, number = key.split("-")
        row = texts[code]
        fact = "Critical error?" if number == "C" else row["reference_facts"][int(number) - 1]
        conflicts.append(dict(id=key, media=row["item_id"], text=row["output_text"], fact=fact,
                              rater_1=a[key], rater_2=b[key], decision=""))
    path = folder / "disagreements.csv"
    if conflicts and not path.exists():
        write_csv(path, conflicts)
        print(f"Agreement saved. Fill {len(conflicts)} decisions in {path}, then run score again.")
        return None
    if path.exists():
        a.update(read_answers(path, conflicts))
    return a


def score(texts, folder):
    answers = compare(texts, folder)
    if answers is None:
        return
    consensus = []
    for entry in form(texts):
        code, number = entry["id"].split("-")
        row = texts[code]
        consensus.append(dict(id=entry["id"], item_id=row["item_id"], condition=row["condition"],
                              fact_number=number, score=answers[entry["id"]]))
    write_csv(folder / "consensus.csv", consensus)
    save_scores(texts, answers, folder, "Two raters after reconciliation")


def save_scores(texts, answers, folder, source):
    combined = defaultdict(list)
    config = json.loads((ROOT / "configs/pilot.json").read_text())
    for mode in ("strict", "partial"):
        rows = []
        for code, row in texts.items():
            scores = [answers[f"{code}-{i}"] for i in range(1, len(row["reference_facts"]) + 1)]
            if mode == "strict":
                scores = [int(s == 1) for s in scores]
            rows.append(dict(row, fact_scores=scores, critical_error=bool(answers[code + "-C"]),
                             annotation_provenance=source))
        config.update(partial_credit=mode == "partial",
                      annotation_provenance=f"{source} ({mode})")
        items, summary = evaluate(rows, config)
        tables = comparison_tables(items)
        save_plot(tables["paired_comparison"], folder / f"{mode}.png", mode)
        tables.update(item_metrics=items, summary=summary)
        for name, records in tables.items():
            combined[name].extend(dict(mode=mode, **r) for r in records)
    save_tables(folder, combined)
    print(f"Reviewed scores: {folder / 'summary.csv'}")


def reproduce_review(rows):
    texts = blind_texts(rows)
    expected = {r["id"] for r in form(texts)} | {code + "-C" for code in texts}
    first, second, final = {}, {}, {}
    with (ROOT / "data/pilot/review_scores.csv").open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            key = row["id"]
            if key not in expected:
                raise ValueError(f"Unknown or duplicate rating: {key}")
            expected.remove(key)
            text = texts[key.split("-")[0]]
            if any(row[k] != text[k] for k in ("item_id", "condition")):
                raise ValueError(f"Wrong text for {key}")
            allowed = (0, 1) if key.endswith("-C") else (0, 0.5, 1)
            for name, votes in (("rater_1", first), ("rater_2", second), ("final", final)):
                votes[key] = float(row[name])
                if votes[key] not in allowed:
                    raise ValueError(f"Invalid {name} score for {key}")
    if expected:
        raise ValueError(f"Missing ratings: {sorted(expected)}")
    out = ROOT / "results/review"
    out.mkdir(parents=True, exist_ok=True)
    save_agreement(texts, first, second, out)
    save_scores(texts, final, out, "Reviewer consensus after AI-assisted review")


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
