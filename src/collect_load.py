"""Time the scorer on several sizes of the synthetic dataset."""

import argparse
from copy import deepcopy
import json
from pathlib import Path
import random

import yaml

from benchmark import evaluate, validate_rows
from collector import collect, load_settings, summarize, write_log


def build_workload(base_rows, size):
    """Repeat complete manual/AI pairs, assigning unique IDs to every copy."""
    validate_rows(base_rows)
    if type(size) is not int or size < 1 or size % len(base_rows):
        raise ValueError("Each input size must be a positive multiple of the sample size.")
    workload = []
    for copy_index in range(size // len(base_rows)):
        for original in base_rows:
            row = deepcopy(original)
            row["item_id"] = f"copy{copy_index:04d}::{original['item_id']}"
            workload.append(row)
    validate_rows(workload)
    return workload


def workload_order(settings, base_size):
    sizes = settings["input_sizes"]
    if not isinstance(sizes, list) or len(sizes) < 2:
        raise ValueError("input_sizes must contain at least two different sizes.")
    if any(type(size) is not int or size < 1 or size % base_size for size in sizes):
        raise ValueError("Input sizes must be positive integer multiples of the sample size.")
    if len(set(sizes)) != len(sizes):
        raise ValueError("input_sizes must not contain duplicates.")
    seed = settings["load_order_seed"]
    if type(seed) is not int or seed < 0:
        raise ValueError("load_order_seed must be a nonnegative integer.")
    order = sizes.copy()
    random.Random(seed).shuffle(order)
    return order


def run(config_path, log_override=None):
    settings, benchmark_config, base_rows, log_path = load_settings(config_path, log_override)
    if benchmark_config.get("dataset_type") != "synthetic_smoke_test":
        raise ValueError("Only the synthetic sample can be repeated for load testing.")
    validate_rows(base_rows)
    order = workload_order(settings, len(base_rows))
    if log_path.exists():
        raise FileExistsError(
            f"Log already exists: {log_path}. Keep it; use --log-path with a new filename."
        )

    # Keep copying outside the timed calls.
    workloads = [(size, build_workload(base_rows, size)) for size in order]
    all_records, summaries = [], []
    for size, rows in workloads:
        records = collect(evaluate, rows, benchmark_config, settings)
        for record in records:
            record["workload_kind"] = "replicated_synthetic_sample"
            record["base_input_records"] = len(base_rows)
            record["load_order_seed"] = settings["load_order_seed"]
        summary = summarize(records)
        summary["input_records"] = size
        summaries.append(summary)
        all_records.extend(records)

    write_log(log_path, all_records)
    return summaries, log_path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    default = Path(__file__).resolve().parents[1] / "configs/load.yaml"
    parser.add_argument("--config", type=Path, default=default)
    parser.add_argument("--log-path", help="Optional new filename, relative to the project root.")
    args = parser.parse_args()
    try:
        summaries, log_path = run(args.config, args.log_path)
    except (OSError, ValueError, KeyError, TypeError, yaml.YAMLError) as exc:
        parser.exit(1, f"Load collection error: {exc}\n")
    print(json.dumps(summaries, indent=2, allow_nan=False))
    print(f"JSONL log: {log_path}")
    print("duration_ms measures one call on the full synthetic batch.")
    if any(row["failed_runs"] or row["warmup_errors"] for row in summaries):
        parser.exit(1, "Execution errors were recorded; retain them and inspect the log.\n")


if __name__ == "__main__":
    main()
