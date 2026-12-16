"""Score paired texts using saved fact ratings and word errors."""

import argparse
import csv
import json
import math
import platform
import re
import statistics
from collections import defaultdict
from pathlib import Path

from data_io import guard_outputs, read_json, read_jsonl, sha256

EXPORTS = ("item_metrics.csv", "summary.csv", "run_metadata.json")


def tokens(text):
    """Case-insensitive Unicode words; punctuation is discarded in both texts."""
    return re.findall(r"\w+", text.casefold())


def word_errors(reference, hypothesis, tokenize=tokens):
    """Return word-level Levenshtein distance and reference word count."""
    ref, hyp = tokenize(reference), tokenize(hypothesis)
    if not ref:
        raise ValueError("Audio reference must contain at least one word.")
    previous = list(range(len(hyp) + 1))
    for i, ref_word in enumerate(ref, 1):
        current = [i]
        for j, hyp_word in enumerate(hyp, 1):
            current.append(min(current[-1] + 1, previous[j] + 1,
                               previous[j - 1] + (ref_word != hyp_word)))
        previous = current
    return previous[-1], len(ref)


def validate_output(row, allow_missing_archival_time, partial):
    if row["track"] not in ("audio", "image"):
        raise ValueError("track must be audio or image.")
    if row["condition"] not in ("manual", "ai"):
        raise ValueError("condition must be manual or ai.")
    if not isinstance(row["item_id"], str) or not row["item_id"].strip():
        raise ValueError("item_id must be a nonempty string.")
    if row["status"] not in ("success", "failed"):
        raise ValueError("status must be success or failed.")
    if type(row["critical_error"]) is not bool:
        raise ValueError("critical_error must be true or false.")
    elapsed = row["preparation_time_s"]
    unknown_time = (
        allow_missing_archival_time and elapsed is None
        and row["condition"] == "manual"
        and row.get("source_url")
        and row.get("time_provenance") == "not_recorded_in_source"
    )
    if not unknown_time:
        if type(elapsed) not in (int, float) or not math.isfinite(elapsed) or elapsed < 0:
            raise ValueError("preparation_time_s must be finite and nonnegative.")

    facts, scores = row["reference_facts"], row["fact_scores"]
    if not isinstance(facts, list) or not facts:
        raise ValueError("At least one reference fact is required.")
    if any(not isinstance(f, str) or not f.strip() for f in facts):
        raise ValueError("reference_facts must contain nonempty strings.")
    allowed = (0, 0.5, 1) if partial else (0, 1)
    number_types = (int, float) if partial else (int,)
    if not isinstance(scores, list) or len(scores) != len(facts):
        raise ValueError("Each reference fact needs one score.")
    if any(type(s) not in number_types or s not in allowed for s in scores):
        raise ValueError(f"Provide one score from {allowed} per reference fact.")
    if not isinstance(row["output_text"], str):
        raise ValueError("output_text must be a string.")
    if row["status"] == "failed":
        if any(scores) or row["output_text"].strip() or row["critical_error"]:
            raise ValueError("Failed attempts need empty output, zero scores and no critical flag.")
    elif not row["output_text"].strip():
        raise ValueError("Empty output must be marked failed.")
    if row["track"] == "audio":
        if not isinstance(row.get("reference_text"), str) or not tokens(row["reference_text"]):
            raise ValueError("Audio rows require a nonempty reference transcript.")


def validate_rows(rows, *, allow_missing_archival_time=False, partial=False):
    if not rows:
        raise ValueError("Dataset is empty.")
    pairs = defaultdict(dict)
    for row in rows:
        validate_output(row, allow_missing_archival_time, partial)
        key = (row["track"], row["item_id"])
        if row["condition"] in pairs[key]:
            raise ValueError(f"Duplicate condition for {key}.")
        pairs[key][row["condition"]] = row
    for key, pair in pairs.items():
        if set(pair) != {"manual", "ai"}:
            raise ValueError(f"Missing manual/ai pair for {key}.")
        for field in ("reference_facts", "reference_text"):
            if pair["manual"].get(field) != pair["ai"].get(field):
                raise ValueError(f"Both conditions must share the same {field} for {key}.")


def score_item(row, dataset_type):
    points = sum(row["fact_scores"])
    total = len(row["reference_facts"])
    errors, reference_words = (None, None)
    if row["track"] == "audio" and row["status"] == "success":
        errors, reference_words = word_errors(row["reference_text"], row["output_text"])
    item = {
        "dataset_type": dataset_type,
        "item_id": row["item_id"], "track": row["track"],
        "condition": row["condition"], "status": row["status"],
        "correct_facts": points,
        "total_facts": total,
        "quality_pct": 100 * points / total,
        "wer_pct": None if errors is None else 100 * errors / reference_words,
        "word_errors": errors, "reference_words": reference_words,
        "preparation_time_s": row["preparation_time_s"],
        "critical_error": row["critical_error"],
    }
    if dataset_type == "archival_pilot":
        from pilot_stats import english_words

        edits = words = None
        if reference_words:
            edits, words = word_errors(row["reference_text"], row["output_text"], english_words)
        item.update(normalized_word_errors=edits, normalized_reference_words=words,
                    normalized_wer_pct=100 * edits / words if words else None)
    return item


def validate_limits(config):
    thresholds = config["guardrails"]
    for name in ("max_critical_error_rate_pct", "max_failure_rate_pct"):
        value = thresholds[name]
        if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 100:
            raise ValueError(f"{name} must be a percentage from 0 to 100.")


def passes_limits(critical_rate, failure_rate, config):
    limits = config["guardrails"]
    return (critical_rate <= limits["max_critical_error_rate_pct"]
            and failure_rate <= limits["max_failure_rate_pct"])


def summarize_group(track, condition, group, config):
    successes = [r for r in group if r["status"] == "success"]
    timed = [r for r in successes if r["preparation_time_s"] is not None]
    audio = [r for r in successes if r["reference_words"] is not None]
    n = len(group)
    critical_rate = 100 * sum(r["critical_error"] for r in group) / n
    failure_rate = 100 * (n - len(successes)) / n
    result = {
        "dataset_type": config["dataset_type"], "track": track, "condition": condition,
        "n_attempts": n, "n_successes": len(successes),
        "mean_quality_pct": statistics.mean(r["quality_pct"] for r in group),
        "wer_pct_successful_audio": (100 * sum(r["word_errors"] for r in audio)
                                     / sum(r["reference_words"] for r in audio)) if audio else None,
        "median_preparation_time_s_successes": statistics.median(
            r["preparation_time_s"] for r in timed) if timed else None,
        "critical_error_rate_pct": critical_rate,
        "failure_rate_pct": failure_rate,
        "guardrails_pass": passes_limits(critical_rate, failure_rate, config),
    }
    if config["dataset_type"] == "archival_pilot":
        from pilot_stats import group_stats

        result.update(
            **group_stats(group, audio),
            n_timed_successes=len(timed),
            n_successes_missing_time=len(successes) - len(timed),
            annotation_provenance=config.get("annotation_provenance", "unspecified"),
            baseline_provenance=config.get("baseline_provenance", "unspecified"),
        )
    return result


def evaluate(rows, config):
    dataset_type = config["dataset_type"]
    if dataset_type not in ("synthetic_smoke_test", "research", "archival_pilot"):
        raise ValueError("dataset_type must be synthetic_smoke_test, research or archival_pilot.")
    pilot = dataset_type == "archival_pilot"
    validate_rows(rows, allow_missing_archival_time=pilot, partial=config.get("partial_credit", False))
    validate_limits(config)

    items = []
    groups = defaultdict(list)
    for row in sorted(rows, key=lambda r: (r["track"], r["item_id"], r["condition"])):
        item = score_item(row, dataset_type)
        items.append(item)
        groups[row["track"], row["condition"]].append(item)
    summaries = [summarize_group(track, condition, group, config)
                 for (track, condition), group in sorted(groups.items())]
    return items, summaries


def write_csv(path, rows, *, digits=6, fields=None):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields or list(rows[0]), lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: round(v, digits) if digits is not None and type(v) is float else v
                             for k, v in row.items()})


def run(config_path):
    config_path = Path(config_path).resolve()
    config = read_json(config_path)
    project_root = config_path.parent.parent
    output_dir = (project_root / config["output_dir"]).resolve()
    data_path = (project_root / config.get("data_path", "")).resolve()
    if data_path in [output_dir / name for name in EXPORTS]:
        raise ValueError("Cannot overwrite the input dataset.")
    with guard_outputs(output_dir, EXPORTS):
        if not config.get("data_path"):
            raise ValueError("Missing data_path.")
        items, summaries = evaluate(read_jsonl(data_path), config)
        metadata = run_metadata(config, config_path, data_path)
        output_dir.mkdir(parents=True, exist_ok=True)
        write_csv(output_dir / "item_metrics.csv", items)
        write_csv(output_dir / "summary.csv", summaries)
        (output_dir / "run_metadata.json").write_text(
            json.dumps(metadata, indent=2) + "\n", encoding="utf-8"
        )
    print(f"Processed {len(items)} records ({config['dataset_type']}).")
    if config["dataset_type"] == "synthetic_smoke_test":
        print("DEMO DATA ONLY: these are not research findings or actual AI outputs.")
    elif config["dataset_type"] == "archival_pilot":
        print("ARCHIVAL PILOT: published-text baseline; not a new controlled human study.")
    print(f"Saved {len(summaries)} group summaries in {output_dir.name}/summary.csv")
    return items, summaries


def run_metadata(config, config_path, data_path):
    metadata = {
        "dataset_type": config["dataset_type"],
        "python_version": platform.python_version(),
        "data_sha256": sha256(data_path),
        "config_sha256": sha256(config_path),
        "script_sha256": sha256(__file__),
        "wer_normalization": "Unicode words; casefold; punctuation discarded",
    }
    if config["dataset_type"] == "archival_pilot":
        from pilot_stats import RESAMPLES, SEED
        from importlib.metadata import version
        metadata.update(bootstrap_resamples=RESAMPLES, bootstrap_seed=SEED,
                        ci_method="95% percentile bootstrap of mean Q across materials",
                        normalized_wer=f"Whisper EnglishTextNormalizer ({version('whisper-normalizer')})",
                        stats_sha256=sha256(Path(__file__).with_name("pilot_stats.py")))
        metadata.update({k: config[k] for k in ("annotation_provenance", "baseline_provenance")})
    return metadata


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    default = Path(__file__).resolve().parents[1] / "configs/config.json"
    parser.add_argument("--config", type=Path, default=default)
    args = parser.parse_args()
    try:
        run(args.config)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(1, f"Benchmark error: {exc}\n")


if __name__ == "__main__":
    main()
