"""Run Whisper and BLIP on the locked media and keep every attempt."""

import argparse
import json
import os
import platform
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

from data_io import read_json, sha256

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "configs/pilot_models.json"
PACKAGES = ("faster-whisper", "ctranslate2", "av", "transformers", "torch", "Pillow", "numpy")


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def verify_inputs(root=ROOT):
    lock_path = root / "data/pilot/reference_lock.json"
    lock = read_json(lock_path)
    required = {
        "docs/pilot_protocol.md", "configs/pilot_models.json", "data/pilot/reference_facts.json",
        "data/pilot/blind_inputs.json", "data/pilot/materials.json",
    }
    if not isinstance(lock["files"], dict) or not required.issubset(lock["files"]):
        raise ValueError("Incomplete reference lock.")
    for name, expected in lock["files"].items():
        if sha256(root / name) != expected:
            raise ValueError(f"Frozen input changed: {name}")

    inputs = read_json(root / "data/pilot/blind_inputs.json")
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


def load_model(track, directory, runtime):
    if track == "audio":
        from faster_whisper import WhisperModel

        model = WhisperModel(str(directory), local_files_only=True, **runtime)
        return model, None

    import torch
    from transformers import BlipForConditionalGeneration, BlipProcessor

    torch.set_num_threads(runtime["torch_threads"])
    processor = BlipProcessor.from_pretrained(str(directory), local_files_only=True)
    model = BlipForConditionalGeneration.from_pretrained(str(directory), local_files_only=True)
    model.to(device=runtime["device"], dtype=getattr(torch, runtime["dtype"]))
    return model.eval(), processor


def generate(path, model, processor, settings):
    if processor is None:
        segments, info = model.transcribe(str(path), **settings["generation"])
        # Whisper returns a lazy iterator. Consume it before stopping the timer.
        segments = list(segments)
        text = "".join(s.text for s in segments).strip()
        return text, {
            "segments": [vars(s) for s in segments], "language": info.language,
            "language_probability": info.language_probability, "duration_s": info.duration,
        }

    import torch
    from PIL import Image

    prompt = settings["runtime"]["prompt"]
    with Image.open(path) as image:
        inputs = processor(images=image.convert("RGB"), text=prompt, return_tensors="pt")
    inputs = inputs.to(device=model.device, dtype=model.dtype)
    with torch.inference_mode():
        tokens = model.generate(**inputs, **settings["generation"])[0]
    text = processor.decode(tokens, skip_special_tokens=True)
    return text, {"token_ids": tokens.tolist(), "prompt": prompt}


def attempt(item, model, processor, settings, lock_hash):
    record = dict(item, model_id=settings["model_id"], model_revision=settings["revision"],
                  parameters=settings["generation"], reference_lock_sha256=lock_hash,
                  started_at_utc=utc_now())
    start = perf_counter()
    try:
        text, raw = generate(ROOT / item["material_path"], model, processor, settings)
        elapsed = perf_counter() - start
        if text.strip():
            record.update(status="success", output_text=text, raw=raw, error=None)
        else:
            record.update(status="failed", output_text="", raw=raw, error="Empty model output")
    except Exception as error:
        elapsed = perf_counter() - start
        record.update(status="failed", output_text="", raw=None,
                      error=f"{type(error).__name__}: {error}")
    record.update(preparation_time_s=elapsed, finished_at_utc=utc_now())
    return record


def save_metadata(folder, metadata):
    (folder / "run_metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")


def run_track(track, directory, inputs, journal, metadata):
    settings = metadata["models"][track]
    directory = Path(directory).resolve()
    weight = "model.bin" if track == "audio" else "pytorch_model.bin"
    metadata["weight_sha256"][track] = sha256(directory / weight)
    start = perf_counter()
    model, processor = load_model(track, directory, settings["runtime"])
    metadata["model_load_seconds"][track] = perf_counter() - start
    save_metadata(Path(journal.name).parent, metadata)
    for item in inputs:
        if item["track"] != track:
            continue
        row = attempt(item, model, processor, settings, metadata["reference_lock_sha256"])
        journal.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")
        journal.flush()
        os.fsync(journal.fileno())
        metadata["counts"][track][row["status"]] += 1
        print(item["item_id"], row["status"], f"{row['preparation_time_s']:.3f}s",
              row["error"] or row["output_text"], flush=True)


def run(args):
    inputs, lock_hash = verify_inputs()
    config = read_json(CONFIG)
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=False)
    journal_path = out / "outputs.jsonl"
    counts = {track: {"success": 0, "failed": 0} for track in ("audio", "image")}
    metadata = {
        "started_at_utc": utc_now(), "reference_lock_sha256": lock_hash,
        "runner_sha256": sha256(__file__), "config_sha256": sha256(CONFIG),
        "platform": platform.platform(), "machine": platform.machine(),
        "python_version": platform.python_version(), "seed": 42,
        "timing": "Media decoding through text decoding, excluding model loading.",
        "warmup_generations": 0, "models": config, "counts": counts,
        "model_load_seconds": {}, "weight_sha256": {}, "status": "incomplete",
    }
    repair = ROOT / "data/pilot/environment_repair.json"
    if repair.exists():
        metadata["environment_repair_sha256"] = sha256(repair)

    try:
        save_metadata(out, metadata)
        metadata["versions"] = {p: version(p) for p in PACKAGES}
        import numpy as np
        import torch

        torch.manual_seed(metadata["seed"])
        np.random.seed(metadata["seed"])
        with journal_path.open("x", encoding="utf-8") as journal:
            for track in counts:
                directory = args.audio_model_dir if track == "audio" else args.image_model_dir
                run_track(track, directory, inputs, journal, metadata)
        metadata["status"] = "failed" if any(c["failed"] for c in counts.values()) else "success"
    except Exception as error:
        metadata["error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        metadata["finished_at_utc"] = utc_now()
        if journal_path.exists():
            metadata["outputs_sha256"] = sha256(journal_path)
        total = sum(c["success"] for c in counts.values())
        failed = sum(c["failed"] for c in counts.values())
        skipped = len(inputs) - total - failed
        metadata["summary"] = dict(success=total, failed=failed, unattempted=skipped)
        save_metadata(out, metadata)
        for track, count in counts.items():
            print(f"{track}: {count['success']} successful, {count['failed']} failed")
        print(f"Total: {total} successful, {failed} failed, {skipped} unattempted")
    return metadata


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audio-model-dir", required=True)
    parser.add_argument("--image-model-dir", required=True)
    parser.add_argument("--output-dir", required=True, help="New directory; refuses overwrite")
    args = parser.parse_args()
    try:
        metadata = run(args)
    except Exception as error:
        parser.exit(1, f"Generation error: {error}\n")
    if metadata["status"] != "success":
        parser.exit(1, "Some generations failed. See outputs.jsonl for details.\n")


if __name__ == "__main__":
    main()
