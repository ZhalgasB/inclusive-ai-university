"""Inspect the eight synthetic examples before running the benchmark."""

from pathlib import Path

import pandas as pd

from benchmark import validate_rows
from data_io import read_jsonl


def inspect(path):
    rows = read_jsonl(path)
    validate_rows(rows)
    data = pd.DataFrame(rows)
    columns = ["item_id", "track", "condition", "status", "preparation_time_s", "critical_error"]
    print(f"Validated {len(rows)} records")
    print(data[columns].to_string(index=False))

    data["failed"] = data["status"].eq("failed")
    rates = data.groupby(["track", "condition"]).agg(
        attempts=("item_id", "size"),
        failure_rate_pct=("failed", "mean"),
        critical_error_rate_pct=("critical_error", "mean"),
    )
    rates[["failure_rate_pct", "critical_error_rate_pct"]] *= 100
    print("\nRates per group (%)")
    print(rates.to_string())


if __name__ == "__main__":
    try:
        inspect(Path(__file__).resolve().parents[1] / "data/sample/annotations.jsonl")
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise SystemExit(f"Annotation error: {error}")
