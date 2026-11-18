"""Restore the 20 selected source files and verify their committed hashes."""

import hashlib
import json
from pathlib import Path
import urllib.request

ROOT = Path(__file__).resolve().parents[1]


def main():
    records = json.loads((ROOT / "data/pilot/materials.json").read_text())
    for row in records:
        path = ROOT / row["material_path"]
        if path.exists():
            data = path.read_bytes()
        else:
            request = urllib.request.Request(row["download_url"],
                                             headers={"User-Agent": "inclusive-ai-university/1.0"})
            with urllib.request.urlopen(request, timeout=120) as response:
                data = response.read()
        if hashlib.sha256(data).hexdigest() != row["sha256"]:
            raise ValueError(f"Source hash mismatch: {row['item_id']}; refusing replacement")
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        print(row["item_id"], "verified")


if __name__ == "__main__":
    main()
