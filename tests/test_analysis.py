"""Check the saved pilot and the optional two-rater workflow."""

import csv
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from benchmark import evaluate, word_errors, write_csv
from build_pilot_dataset import load_pilot
from pilot_stats import english_words, image_sign_test, leave_one_out, mean_ci
from review import agreement, blind_texts, form, prepare, read_answers, score


def read_csv(path):
    with path.open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


class PilotAnalysisTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.facts, _, cls.errors, _ = load_pilot()
        cls.config = json.loads((ROOT / "configs/pilot.json").read_text())
        cls.items, groups = evaluate(cls.rows, cls.config)
        cls.groups = {(g["track"], g["condition"]): g for g in groups}

    def test_scores_and_intervals_use_whole_materials(self):
        self.assertEqual((len(self.rows), len(self.facts), len(self.errors)), (40, 114, 5))
        audio = self.groups["audio", "ai"]
        self.assertEqual((audio["fact_points"], audio["total_facts"], audio["critical_errors"]), (25, 27, 2))
        self.assertAlmostEqual(audio["mean_quality_pct"], 94 + 1/6)
        self.assertAlmostEqual(audio["q_ci95_low"], 85 + 5/6)
        self.assertEqual(audio["q_ci95_high"], 100)
        image = self.groups["image", "manual"]
        self.assertAlmostEqual(image["q_ci95_low"], 50)
        self.assertAlmostEqual(image["q_ci95_high"], 90)
        self.assertEqual(mean_ci([0, 0, 0]), (0, 0))

    def test_whisper_normalization_is_separate_from_original_wer(self):
        self.assertEqual(word_errors("fifteenth", "15th", english_words), (0, 1))
        self.assertEqual(word_errors("fifteenth", "15th"), (1, 1))
        audio = self.groups["audio", "ai"]
        self.assertAlmostEqual(audio["wer_pct_successful_audio"], 100 * 7 / 208)
        self.assertAlmostEqual(audio["normalized_wer_pct"], 100 * 10 / 201)
        self.assertIsNone(self.groups["image", "ai"]["normalized_wer_pct"])

    def test_exact_sign_test_excludes_audio_and_ties(self):
        pairs = [{"track": "image", "delta_ai_minus_published_pp": d} for d in [-1] * 9 + [0]]
        pairs.append({"track": "audio", "delta_ai_minus_published_pp": 1})
        self.assertEqual(image_sign_test(pairs), dict(published_higher=9, model_higher=0,
                                                     ties=1, p_two_sided=2/512))
        self.assertIsNone(image_sign_test(pairs[-2:])["p_two_sided"])

    def test_leave_one_out(self):
        means = {r["omitted"]: r["mean_quality_pct"] for r in leave_one_out(self.items)}
        self.assertEqual(len(means), 20)
        self.assertAlmostEqual(means["audio_03"], 100 * 26 / 27)
        self.assertAlmostEqual(means["audio_07"], 100 * 8.75 / 9)

    def test_partial_credit_is_opt_in(self):
        rows = [dict(r, fact_scores=[0.5] * len(r["reference_facts"])) for r in self.rows[:2]]
        with self.assertRaises(ValueError):
            evaluate(rows, self.config)
        _, groups = evaluate(rows, dict(self.config, partial_credit=True))
        self.assertEqual([g["mean_quality_pct"] for g in groups], [50, 50])

    def test_reproduce_from_clean_copy_without_saved_tables(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "project"
            for name in ("src", "data/pilot", "configs", "docs"):
                shutil.copytree(ROOT / name, root / name)
            script = shutil.copy(ROOT / "reproduce.py", root)
            subprocess.run([sys.executable, script], cwd=temp, check=True, capture_output=True)
            tables = root / "results/pilot"
            self.assertEqual(len(read_csv(tables / "fact_ratings.csv")), 114)
            self.assertEqual(len(read_csv(tables / "paired_comparison.csv")), 20)
            self.assertEqual(read_csv(tables / "image_sign_test.csv")[0]["p_two_sided"], "0.00390625")
            self.assertTrue((root / "reports/figures/pilot_quality.png").is_file())
            self.assertFalse(list(root.rglob("*.pdf")))
            review = root / "results/review"
            agreement = read_csv(review / "agreement.csv")
            self.assertAlmostEqual(float(agreement[0]["kappa"]), 0.134653)
            self.assertEqual(agreement[2]["kappa"], "")
            for mode, means in [("strict", [89.17, 95, 0, 60]), ("partial", [91.67, 97.5, 5, 65])]:
                groups = [r for r in read_csv(review / "summary.csv") if r["mode"] == mode]
                self.assertEqual([round(float(g["mean_quality_pct"]), 2) for g in groups], means)
                self.assertEqual([int(g["critical_errors"]) for g in groups], [2, 0, 3, 0])
                self.assertTrue((review / f"{mode}.png").is_file())


class ReviewTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "review"
        self.texts = blind_texts(load_pilot()[0])
        prepare(self.texts, self.folder)
        self.paths = [self.folder / f"rater_{i}.csv" for i in (1, 2)]

    def test_forms_hide_source_and_do_not_overwrite_answers(self):
        a, b = map(read_csv, self.paths)
        self.assertEqual(len(a), 114)
        self.assertCountEqual(a, b)
        self.assertNotEqual(a, b)
        self.assertEqual(set(a[0]), {"id", "media", "text", "fact", "score", "critical"})
        self.assertEqual(sum(r["critical"] == "" for r in a), 40)
        self.assertTrue(all(r["score"] == "" for r in a))
        with self.assertRaises(FileExistsError):
            prepare(self.texts, self.folder)
        with self.assertRaises(ValueError):
            score(self.texts, self.folder)
        self.assertFalse((self.folder / "agreement.csv").exists())

    def test_known_kappa_and_undefined_case(self):
        self.assertAlmostEqual(agreement([0, 0, 1, 1], [0, 1, 1, 1])["kappa"], 0.5)
        self.assertIsNone(agreement([1, 1], [1, 1])["kappa"])
        self.assertEqual(agreement([1, 0], [0, 1])["kappa"], -1)

    def test_rejects_changed_or_incomplete_forms(self):
        template = form(self.texts)
        valid = [dict(r, score=1, critical=r["critical"] or 0) for r in template]
        for invalid in [valid[:-1], valid + valid[:1], [dict(valid[0], score=2)],
                        [dict(valid[0], critical=0.5)], [dict(valid[0], text="changed")]]:
            write_csv(self.paths[0], invalid)
            with self.assertRaises(ValueError):
                read_answers(self.paths[0], template)

    def test_disagreements_must_be_resolved_before_scoring(self):
        # Artificial votes exist only in the temporary test directory.
        for number, path in enumerate(self.paths):
            rows = read_csv(path)
            for row in rows:
                row["score"] = 1
                if row["critical"] == "":
                    row["critical"] = 0
                if number and row["id"] == "T01-1":
                    row.update(score=0.5, critical=1)
            write_csv(path, rows)
        score(self.texts, self.folder)
        path = self.folder / "disagreements.csv"
        decisions = read_csv(path)
        self.assertEqual(len(decisions), 2)
        self.assertFalse((self.folder / "summary.csv").exists())
        with self.assertRaises(ValueError):
            score(self.texts, self.folder)
        for row in decisions:
            row["decision"] = row["rater_2"]
        write_csv(path, decisions)
        score(self.texts, self.folder)
        self.assertEqual(len(read_csv(self.folder / "consensus.csv")), 114)
        self.assertEqual([r["n"] for r in read_csv(self.folder / "agreement.csv")], ["114", "114", "40"])
        items = read_csv(self.folder / "item_metrics.csv")
        strict = [r for r in items if r["mode"] == "strict"]
        partial = [r for r in items if r["mode"] == "partial"]
        self.assertEqual(sum(r["critical_error"] == "True" for r in strict), 1)
        self.assertLess(min(float(r["quality_pct"]) for r in strict),
                        min(float(r["quality_pct"]) for r in partial))
