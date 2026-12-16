"""Verify or restore pilot media, or download the pinned model weights."""

import argparse
import hashlib
import json
from pathlib import Path
import urllib.request

ROOT = Path(__file__).resolve().parents[1]


def materials():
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


def models(directory):
    from huggingface_hub import snapshot_download
    config = json.loads((ROOT / "configs/pilot_models.json").read_text())
    names = {
        "audio": ["config.json", "model.bin", "tokenizer.json", "vocabulary.*"],
        "image": ["config.json", "preprocessor_config.json", "pytorch_model.bin",
                  "special_tokens_map.json", "tokenizer.json", "tokenizer_config.json", "vocab.txt"],
    }
    for track in ("audio", "image"):
        path = snapshot_download(config[track]["model_id"], revision=config[track]["revision"],
                                 allow_patterns=names[track], local_dir=directory / track)
        print(track, path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", choices=["materials", "models"])
    parser.add_argument("--directory", type=Path, default=ROOT / "models/pilot")
    args = parser.parse_args()
    if args.target == "materials":
        materials()
    else:
        models(args.directory)
