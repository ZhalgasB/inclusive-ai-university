"""Generate unedited local-model outputs from a media-only, locked manifest."""

import argparse
import hashlib
import importlib.metadata
import json
import os
import platform
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter


ROOT = Path(__file__).resolve().parents[1]


def sha256(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def verify_inputs(root=ROOT):
    lock_path = root / "data/pilot/reference_lock.json"
    lock = json.loads(lock_path.read_text())
    for name, expected in lock["files"].items():
        if sha256(root / name) != expected:
            raise ValueError(f"Frozen input changed: {name}")
    inputs = json.loads((root / "data/pilot/blind_inputs.json").read_text())
    if len(inputs) != 20 or len({r["item_id"] for r in inputs}) != 20:
        raise ValueError("Expected 20 unique materials.")
    for track in ("audio", "image"):
        if sum(r["track"] == track for r in inputs) != 10:
            raise ValueError(f"Expected ten {track} materials.")
    for row in inputs:
        if set(row) != {"item_id", "track", "material_path", "sha256"}:
            raise ValueError("Inference manifest must contain media identifiers only.")
        if sha256(root / row["material_path"]) != row["sha256"]:
            raise ValueError(f"Source media changed: {row['item_id']}")
    return sorted(inputs, key=lambda r: r["item_id"]), sha256(lock_path)


def run(args):
    inputs, lock_hash = verify_inputs()
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=False)
    config = json.loads((ROOT / "configs/pilot_models.json").read_text())
    metadata = {
        "started_at_utc": utc_now(), "reference_lock_sha256": lock_hash,
        "runner_sha256": sha256(__file__), "config_sha256": sha256(ROOT / "configs/pilot_models.json"),
        "platform": platform.platform(), "machine": platform.machine(),
        "python_version": platform.python_version(), "seed": 42,
        "timing": "media decoding + preprocessing + full generation + text decoding; excludes model loading/download",
        "warmup_generations": 0, "models": config,
        "versions": {p: importlib.metadata.version(p) for p in
                     ("faster-whisper", "ctranslate2", "av", "transformers", "torch", "Pillow", "numpy")},
        "model_load_seconds": {}, "weight_sha256": {},
    }
    addendum = ROOT / "data/pilot/environment_repair.json"
    if addendum.exists():
        metadata["environment_repair_sha256"] = sha256(addendum)
    meta_path = out / "run_metadata.json"

    def save_meta():
        meta_path.write_text(json.dumps(metadata, indent=2) + "\n")

    save_meta()
    import torch
    import numpy as np
    torch.manual_seed(42)
    np.random.seed(42)
    torch.set_num_threads(4)

    with (out / "outputs.jsonl").open("x", encoding="utf-8") as journal:
        for track in ("audio", "image"):
            model_dir = Path(getattr(args, f"{track}_model_dir")).resolve()
            weight = model_dir / ("model.bin" if track == "audio" else "pytorch_model.bin")
            metadata["weight_sha256"][track] = sha256(weight)
            load_start = perf_counter()
            if track == "audio":
                from faster_whisper import WhisperModel
                model = WhisperModel(str(model_dir), device="cpu", compute_type="int8",
                                     cpu_threads=4, num_workers=1, local_files_only=True)
            else:
                from PIL import Image
                from transformers import BlipProcessor, BlipForConditionalGeneration
                processor = BlipProcessor.from_pretrained(str(model_dir), local_files_only=True)
                model = BlipForConditionalGeneration.from_pretrained(
                    str(model_dir), local_files_only=True).to("cpu").eval()
            metadata["model_load_seconds"][track] = perf_counter() - load_start
            save_meta()
            for item in (r for r in inputs if r["track"] == track):
                record = dict(item, model_id=config[track]["model_id"],
                              model_revision=config[track]["revision"],
                              parameters=config[track]["generation"],
                              reference_lock_sha256=lock_hash, started_at_utc=utc_now())
                started = perf_counter()
                try:
                    if track == "audio":
                        segments, info = model.transcribe(str(ROOT / item["material_path"]),
                                                          **config[track]["generation"])
                        segments = list(segments)  # Lazy inference must finish inside timing.
                        output = "".join(s.text for s in segments).strip()
                        raw = {"segments": [vars(s) for s in segments], "language": info.language,
                               "language_probability": info.language_probability,
                               "duration_s": info.duration}
                    else:
                        with Image.open(ROOT / item["material_path"]) as image:
                            tensor_inputs = processor(images=image.convert("RGB"), return_tensors="pt")
                        with torch.inference_mode():
                            generated = model.generate(**tensor_inputs, **config[track]["generation"])
                        output = processor.decode(generated[0], skip_special_tokens=True)
                        raw = {"token_ids": generated[0].tolist(), "prompt": None}
                    elapsed = perf_counter() - started
                    record.update(output_text=output, status="success" if output.strip() else "failed",
                                  preparation_time_s=elapsed, raw=raw, error=None)
                except Exception as exc:
                    record.update(output_text="", status="failed", preparation_time_s=perf_counter()-started,
                                  raw=None, error=f"{type(exc).__name__}: {exc}")
                record["finished_at_utc"] = utc_now()
                journal.write(json.dumps(record, ensure_ascii=False) + "\n")
                journal.flush()
                os.fsync(journal.fileno())
                print(item["item_id"], record["status"], f"{record['preparation_time_s']:.3f}s",
                      record["output_text"], record["error"] or "", flush=True)
            del model
    metadata["finished_at_utc"] = utc_now()
    metadata["outputs_sha256"] = sha256(out / "outputs.jsonl")
    save_meta()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audio-model-dir", required=True)
    parser.add_argument("--image-model-dir", required=True)
    parser.add_argument("--output-dir", required=True, help="New directory; refuses overwrite")
    run(parser.parse_args())
