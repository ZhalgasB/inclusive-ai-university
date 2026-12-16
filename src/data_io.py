"""Read input records and keep failed runs separate from usable results."""

import hashlib
import json
from contextlib import contextmanager
from pathlib import Path


def sha256(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"{path}, line {exc.lineno}: {exc.msg}") from exc


def read_jsonl(path):
    rows = []
    with Path(path).open(encoding="utf-8") as stream:
        for number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}, line {number}: {exc.msg}") from exc
            if not isinstance(row, dict):
                raise ValueError(f"{path}, line {number}: expected a JSON object.")
            rows.append(row)
    if not rows:
        raise ValueError(f"{path}: no records.")
    return rows


@contextmanager
def guard_outputs(folder, names):
    """Move only this step's exports out of the way if the step fails."""
    folder = Path(folder)
    try:
        yield
    except (Exception, KeyboardInterrupt):
        for name in names:
            path = folder / name
            if path.is_file():
                path.replace(path.with_name(path.name + ".stale"))
        raise
