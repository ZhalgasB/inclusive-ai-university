"""Join locked facts, published baselines, raw AI outputs and provisional ratings."""

import csv
from datetime import datetime
import hashlib
import json
from pathlib import Path

from benchmark import run
from run_pilot_models import verify_inputs, sha256

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/pilot"


def load_jsonl(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def unique_by(rows, fields):
    result = {}
    for row in rows:
        key = tuple(row[f] for f in fields)
        if key in result:
            raise ValueError(f"Duplicate entry: {key}")
        result[key] = row
    return result


def main():
    inputs, lock_hash = verify_inputs()
    frozen = datetime.fromisoformat(json.loads((DATA / "reference_lock.json").read_text())["frozen_at_utc"])
    materials = unique_by(json.loads((DATA / "materials.json").read_text()), ["item_id"])
    refs = unique_by(json.loads((DATA / "reference_facts.json").read_text()), ["item_id"])
    raw_path = DATA / "ai_run/outputs.jsonl"
    model_meta = json.loads((DATA / "ai_run/run_metadata.json").read_text())
    if model_meta["outputs_sha256"] != sha256(raw_path):
        raise ValueError("Raw model output journal changed.")
    generated = unique_by(load_jsonl(raw_path), ["item_id"])
    repair_path = DATA / "environment_repair.json"
    repair = json.loads(repair_path.read_text())
    initial_path = DATA / "ai_run_initial/outputs.jsonl"
    if (model_meta["environment_repair_sha256"] != sha256(repair_path)
            or repair["initial_journal_sha256"] != sha256(initial_path)):
        raise ValueError("Environment-repair history changed.")
    if datetime.fromisoformat(model_meta["started_at_utc"]) <= datetime.fromisoformat(repair["recorded_at_utc"]):
        raise ValueError("Repair decision must precede the repeated run.")
    initial = unique_by(load_jsonl(initial_path), ["item_id"])
    ratings = unique_by(load_jsonl(DATA / "ratings.jsonl"), ["item_id", "condition"])
    ids = {(r["item_id"],) for r in inputs}
    if any(set(index) != ids for index in (materials, refs, generated, initial)):
        raise ValueError("Material, reference and model item sets must match exactly.")
    if set(ratings) != {(i[0], c) for i in ids for c in ("manual", "ai")}:
        raise ValueError("Every item requires exactly two ratings.")

    rows, fact_rows = [], []
    for item in inputs:
        key = (item["item_id"],)
        material, ref, ai = materials[key], refs[key], generated[key]
        if ai["reference_lock_sha256"] != lock_hash or ai["sha256"] != item["sha256"]:
            raise ValueError("Generation must use the frozen reference and media.")
        if datetime.fromisoformat(ai["started_at_utc"]) <= frozen:
            raise ValueError("Reference lock must precede inference.")
        for condition in ("manual", "ai"):
            rating = ratings[(item["item_id"], condition)]
            text = material["published_text"] if condition == "manual" else ai["output_text"]
            if rating["output_sha256"] != hashlib.sha256(text.encode()).hexdigest():
                raise ValueError(f"Rating is for a different output: {item['item_id']} {condition}")
            if len(rating["fact_evidence"]) != len(ref["reference_facts"]):
                raise ValueError("Every fact judgment needs an evidence note.")
            row = {
                "item_id": item["item_id"], "track": item["track"], "condition": condition,
                "status": "success" if condition == "manual" else ai["status"],
                "reference_facts": ref["reference_facts"], "output_text": text,
                "fact_scores": rating["fact_scores"], "critical_error": rating["critical_error"],
                "preparation_time_s": None if condition == "manual" else ai["preparation_time_s"],
                "time_provenance": "not_recorded_in_source" if condition == "manual" else "measured_local_inference",
                "source_url": material["source_url"], "material_sha256": item["sha256"],
                "baseline_kind": material["baseline_kind"],
                "annotation_provenance": rating["annotation_provenance"],
                "reference_lock_sha256": lock_hash,
            }
            if item["track"] == "audio":
                row["reference_text"] = ref["reference_text"]
            if condition == "ai":
                row.update(model_id=ai["model_id"], model_revision=ai["model_revision"])
            rows.append(row)
            for n, (fact, score, evidence) in enumerate(zip(ref["reference_facts"],
                                                          rating["fact_scores"], rating["fact_evidence"]), 1):
                fact_rows.append(dict(item_id=item["item_id"], track=item["track"], condition=condition,
                                      fact_number=n, reference_fact=fact, score=score, evidence=evidence,
                                      annotation_provenance=rating["annotation_provenance"]))
    (DATA / "annotations.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
    items, groups = run(ROOT / "configs/pilot.json")
    out = ROOT / "results/pilot"

    def write(name, records):
        with (out / name).open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(records[0]))
            writer.writeheader()
            writer.writerows(records)

    write("fact_ratings.csv", fact_rows)
    write("outputs.csv", [{k: r.get(k) for k in
                          ("item_id", "track", "condition", "baseline_kind", "status", "output_text",
                           "preparation_time_s", "time_provenance", "source_url", "model_id")}
                         for r in rows])
    by_key = {(r["item_id"], r["condition"]): r for r in items}
    paired = []
    for item in inputs:
        human, ai = (by_key[(item["item_id"], c)] for c in ("manual", "ai"))
        paired.append(dict(item_id=item["item_id"], track=item["track"],
                           published_quality_pct=human["quality_pct"], ai_quality_pct=ai["quality_pct"],
                           delta_ai_minus_published_pp=ai["quality_pct"]-human["quality_pct"],
                           published_wer_pct=human["wer_pct"], ai_wer_pct=ai["wer_pct"],
                           published_preparation_time_s=None, ai_preparation_time_s=ai["preparation_time_s"]))
    write("paired_comparison.csv", paired)
    history = []
    for phase, attempts in (("initial_environment", list(initial.values())),
                            ("repaired_environment", list(generated.values())),
                            ("combined_attempts_not_independent_materials", list(initial.values()) + list(generated.values()))):
        for track in ("audio", "image"):
            group = [r for r in attempts if r["track"] == track]
            failures = sum(r["status"] == "failed" for r in group)
            history.append(dict(phase=phase, track=track, n_attempts=len(group),
                                n_failures=failures, failure_rate_pct=100*failures/len(group)))
    write("execution_history.csv", history)
    audit = {"reference_lock_sha256": lock_hash, "model_journal_sha256": sha256(raw_path),
             "initial_model_journal_sha256": sha256(initial_path),
             "environment_repair_sha256": sha256(repair_path),
             "ratings_sha256": sha256(DATA / "ratings.jsonl"),
             "builder_sha256": sha256(__file__), "material_count": len(inputs),
             "output_count": len(rows), "fact_judgment_count": len(fact_rows),
             "annotation_provenance": "Codex assistant; provisional, unblinded, not independent human evaluation"}
    (out / "audit.json").write_text(json.dumps(audit, indent=2) + "\n")
    print(f"Verified {len(inputs)} materials, {len(rows)} paired outputs, {len(fact_rows)} fact judgments.")


if __name__ == "__main__":
    main()
