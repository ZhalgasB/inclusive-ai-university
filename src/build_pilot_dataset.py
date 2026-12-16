"""Join locked facts, published baselines, raw AI outputs and provisional ratings."""

from datetime import datetime
import hashlib
import json
from pathlib import Path

from benchmark import run, validate_rows, write_csv
from pilot_stats import image_sign_test, leave_one_out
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


def load_pilot():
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
            if (len(rating["fact_evidence"]) != len(ref["reference_facts"])
                    or not all(note.strip() for note in rating["fact_evidence"])):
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
    validate_rows(rows, allow_missing_archival_time=True)
    history = []
    for phase, attempts in (("initial_environment", list(initial.values())),
                            ("repaired_environment", list(generated.values())),
                            ("combined_attempts_not_independent_materials", list(initial.values()) + list(generated.values()))):
        for track in ("audio", "image"):
            group = [r for r in attempts if r["track"] == track]
            failures = sum(r["status"] == "failed" for r in group)
            history.append(dict(phase=phase, track=track, n_attempts=len(group),
                                n_failures=failures, failure_rate_pct=100*failures/len(group)))
    audit = {"reference_lock_sha256": lock_hash, "model_journal_sha256": sha256(raw_path),
             "initial_model_journal_sha256": sha256(initial_path),
             "environment_repair_sha256": sha256(repair_path),
             "ratings_sha256": sha256(DATA / "ratings.jsonl"),
             "builder_sha256": sha256(__file__), "material_count": len(inputs),
             "output_count": len(rows), "fact_judgment_count": len(fact_rows),
             "annotation_provenance": "Codex assistant; provisional, unblinded, not independent human evaluation"}
    critical = [{"item_id": key[0], "condition": key[1], "reason": r["critical_error_note"]}
                for key, r in ratings.items() if r["critical_error"]]
    return rows, fact_rows, history, critical, audit


def comparison_tables(items):
    published = {r["item_id"]: r for r in items if r["condition"] == "manual"}
    pairs = []
    for ai in items:
        if ai["condition"] != "ai":
            continue
        source = published[ai["item_id"]]
        pairs.append(dict(item_id=ai["item_id"], track=ai["track"],
                          published_quality_pct=source["quality_pct"], ai_quality_pct=ai["quality_pct"],
                          delta_ai_minus_published_pp=ai["quality_pct"] - source["quality_pct"],
                          published_wer_pct=source["wer_pct"], ai_wer_pct=ai["wer_pct"],
                          published_preparation_time_s=None, ai_preparation_time_s=ai["preparation_time_s"]))
    return {
        "paired_comparison": pairs,
        "leave_one_out": leave_one_out(items),
        "image_sign_test": [image_sign_test(pairs)],
    }


def save_tables(out, tables):
    for name, records in tables.items():
        write_csv(out / f"{name}.csv", records, digits=None if name == "image_sign_test" else 6)


def main():
    rows, facts, history, critical, audit = load_pilot()
    data = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    (DATA / "annotations.jsonl").write_text(data, encoding="utf-8")
    items, _ = run(ROOT / "configs/pilot.json")
    out = ROOT / "results/pilot"
    write_csv(out / "fact_ratings.csv", facts)
    write_csv(out / "execution_history.csv", history)
    write_csv(out / "critical_errors.csv", critical, fields=["item_id", "condition", "reason"])
    fields = ("item_id", "track", "condition", "baseline_kind", "status", "output_text",
              "preparation_time_s", "time_provenance", "source_url", "model_id")
    write_csv(out / "outputs.csv", [{k: r.get(k) for k in fields} for r in rows], digits=None)
    save_tables(out, comparison_tables(items))
    (out / "audit.json").write_text(json.dumps(audit, indent=2) + "\n")
    print(f"Verified {audit['material_count']} materials, {len(rows)} texts and {len(facts)} judgments.")
    return rows


if __name__ == "__main__":
    main()
