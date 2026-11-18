"""Download the exact model revisions used in the pilot into a chosen directory."""

import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", required=True, help="Local weights directory, outside Git")
    args = parser.parse_args()
    from huggingface_hub import snapshot_download
    config = json.loads((Path(__file__).resolve().parents[1] / "configs/pilot_models.json").read_text())
    names = {
        "audio": ["config.json", "model.bin", "tokenizer.json", "vocabulary.*"],
        "image": ["config.json", "preprocessor_config.json", "pytorch_model.bin",
                  "special_tokens_map.json", "tokenizer.json", "tokenizer_config.json", "vocab.txt"],
    }
    for track in ("audio", "image"):
        path = snapshot_download(config[track]["model_id"], revision=config[track]["revision"],
                                 allow_patterns=names[track], local_dir=Path(args.directory) / track)
        print(track, path)


if __name__ == "__main__":
    main()
