"""Join locked facts, published baselines, raw AI outputs and provisional ratings."""

from datetime import datetime
import hashlib
import json
from pathlib import Path

from benchmark import EXPORTS as SCORE_FILES, run, validate_rows, write_csv
from pilot_stats import image_sign_test, leave_one_out
from data_io import guard_outputs, read_json, read_jsonl, sha256
from run_pilot_models import verify_inputs

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/pilot"
OUT = ROOT / "results/pilot"
EXPORTS = SCORE_FILES + (
    "fact_ratings.csv", "execution_history.csv", "critical_errors.csv", "outputs.csv",
    "paired_comparison.csv", "leave_one_out.csv", "image_sign_test.csv", "audit.json",
)


def unique_by(rows, *fields):
    result = {}
    for row in rows:
        key = row[fields[0]] if len(fields) == 1 else tuple(row[f] for f in fields)
        if key in result:
            raise ValueError(f"Duplicate entry: {key}")
        result[key] = row
    return result


def load_generation(folder, inputs, lock_hash):
    meta = read_json(folder / "run_metadata.json")
    journal = folder / "outputs.jsonl"
    if meta["outputs_sha256"] != sha256(journal):
        raise ValueError(f"Changed model journal: {journal}")
    if meta["reference_lock_sha256"] != lock_hash:
        raise ValueError("Model run used a different reference lock.")
    if meta["config_sha256"] != sha256(ROOT / "configs/pilot_models.json"):
        raise ValueError("Model settings differ from the frozen configuration.")

    frozen = datetime.fromisoformat(read_json(DATA / "reference_lock.json")["frozen_at_utc"])
    outputs = unique_by(read_jsonl(journal), "item_id")
    if set(outputs) != {r["item_id"] for r in inputs}:
        raise ValueError("Incomplete model journal.")
    for item in inputs:
        record = outputs[item["item_id"]]
        if record["reference_lock_sha256"] != lock_hash or record["sha256"] != item["sha256"]:
            raise ValueError("Generation must use the frozen reference and media.")
        if datetime.fromisoformat(record["started_at_utc"]) <= frozen:
            raise ValueError("Reference lock must precede inference.")
    return outputs, meta


def execution_history(initial, repaired):
    phases = {
        "initial_environment": initial,
        "repaired_environment": repaired,
        "combined_attempts_not_independent_materials": initial + repaired,
    }
    history = []
    for phase, attempts in phases.items():
        for track in ("audio", "image"):
            group = [r for r in attempts if r["track"] == track]
            failures = sum(r["status"] == "failed" for r in group)
            history.append(dict(phase=phase, track=track, n_attempts=len(group),
                                n_failures=failures, failure_rate_pct=100 * failures / len(group)))
    return history


def annotated_output(item, material, ref, ai, rating, condition):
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
        "reference_lock_sha256": ai["reference_lock_sha256"],
    }
    if item["track"] == "audio":
        row["reference_text"] = ref["reference_text"]
    if condition == "ai":
        row.update(model_id=ai["model_id"], model_revision=ai["model_revision"])
    return row


def load_pilot():
    inputs, lock_hash = verify_inputs()
    initial, old_meta = load_generation(DATA / "ai_run_initial", inputs, lock_hash)
    generated, meta = load_generation(DATA / "ai_run", inputs, lock_hash)
    repair_path = DATA / "environment_repair.json"
    repair = read_json(repair_path)
    if (meta["environment_repair_sha256"] != sha256(repair_path)
            or repair["initial_journal_sha256"] != old_meta["outputs_sha256"]):
        raise ValueError("Environment-repair history changed.")
    repaired_at = datetime.fromisoformat(repair["recorded_at_utc"])
    if datetime.fromisoformat(meta["started_at_utc"]) <= repaired_at:
        raise ValueError("Repair decision must precede the repeated run.")

    materials = unique_by(read_json(DATA / "materials.json"), "item_id")
    refs = unique_by(read_json(DATA / "reference_facts.json"), "item_id")
    ratings = unique_by(read_jsonl(DATA / "ratings.jsonl"), "item_id", "condition")
    if set(materials) != set(generated) or set(refs) != set(generated):
        raise ValueError("Material, reference and model item sets must match exactly.")
    if set(ratings) != {(key, c) for key in generated for c in ("manual", "ai")}:
        raise ValueError("Every item requires exactly two ratings.")

    rows, fact_rows = [], []
    for item in inputs:
        key = item["item_id"]
        for condition in ("manual", "ai"):
            rating = ratings[key, condition]
            row = annotated_output(item, materials[key], refs[key], generated[key], rating, condition)
            rows.append(row)
            facts = zip(row["reference_facts"], row["fact_scores"], rating["fact_evidence"], strict=True)
            for n, (fact, score, evidence) in enumerate(facts, 1):
                fact_rows.append(dict(item_id=key, track=item["track"], condition=condition,
                                      fact_number=n, reference_fact=fact, score=score, evidence=evidence,
                                      annotation_provenance=rating["annotation_provenance"]))
    validate_rows(rows, allow_missing_archival_time=True)
    history = execution_history(list(initial.values()), list(generated.values()))
    audit = {"reference_lock_sha256": lock_hash, "model_journal_sha256": meta["outputs_sha256"],
             "initial_model_journal_sha256": old_meta["outputs_sha256"],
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


def build_tables():
    rows, facts, history, critical, audit = load_pilot()
    data = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    (DATA / "annotations.jsonl").write_text(data, encoding="utf-8")
    items, _ = run(ROOT / "configs/pilot.json")
    out = OUT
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


def main():
    with guard_outputs(OUT, EXPORTS):
        return build_tables()


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise SystemExit(f"Pilot data error: {error}")
