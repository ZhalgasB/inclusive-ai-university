"""Prevent archival data from masquerading as a timed prospective study."""

import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from benchmark import evaluate
from run_pilot_models import verify_inputs


class ArchivalPilotTests(unittest.TestCase):
    def setUp(self):
        self.rows = [json.loads(line) for line in
                     (ROOT / "data/sample/annotations.jsonl").read_text().splitlines()][:2]
        self.config = json.loads((ROOT / "configs/config.json").read_text())
        self.config.update(dataset_type="archival_pilot",
                           annotation_provenance="test", baseline_provenance="published source")
        self.rows[0].update(preparation_time_s=None, source_url="https://example.org/source",
                            time_provenance="not_recorded_in_source")

    def test_archival_missing_time_is_not_zero(self):
        items, groups = evaluate(self.rows, self.config)
        manual = next(g for g in groups if g["condition"] == "manual")
        self.assertIsNone(manual["median_preparation_time_s_successes"])
        self.assertEqual(manual["n_timed_successes"], 0)
        self.assertEqual(manual["n_successes_missing_time"], 1)
        self.assertIsNone(next(i for i in items if i["condition"] == "manual")["preparation_time_s"])

    def test_prospective_research_still_requires_measured_time(self):
        for kind in ("research", "synthetic_smoke_test"):
            with self.assertRaises(ValueError):
                evaluate(self.rows, dict(self.config, dataset_type=kind))

    def test_unknown_archival_time_requires_provenance(self):
        for key in ("source_url", "time_provenance"):
            rows = copy.deepcopy(self.rows)
            rows[0].pop(key)
            with self.assertRaises(ValueError):
                evaluate(rows, self.config)

    def test_ai_cannot_claim_missing_archival_time(self):
        self.rows[1].update(preparation_time_s=None, source_url="https://example.org/source",
                            time_provenance="not_recorded_in_source")
        with self.assertRaises(ValueError):
            evaluate(self.rows, self.config)

    def test_reference_lock_and_material_count(self):
        inputs, lock_hash = verify_inputs()
        self.assertEqual(len(inputs), 20)
        self.assertEqual(len(lock_hash), 64)

    def test_modified_media_is_detected(self):
        import shutil
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            shutil.copytree(ROOT / "data/pilot", root / "data/pilot")
            (root / "docs").mkdir()
            shutil.copy2(ROOT / "docs/pilot_protocol.md", root / "docs/pilot_protocol.md")
            (root / "configs").mkdir()
            shutil.copy2(ROOT / "configs/pilot_models.json", root / "configs/pilot_models.json")
            media = root / "data/pilot/materials/audio/audio_01.wav"
            media.write_bytes(media.read_bytes() + b"changed")
            with self.assertRaisesRegex(ValueError, "Source media changed"):
                verify_inputs(root)


if __name__ == "__main__":
    unittest.main()
