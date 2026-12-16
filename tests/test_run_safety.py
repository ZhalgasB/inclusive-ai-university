"""Check input failures and repeat runs without changing the saved experiment."""

import csv
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import review
import run_pilot_models as runner
from benchmark import run
from build_pilot_dataset import load_pilot
from data_io import read_json, read_jsonl, sha256
from plot_pilot import plot_pairs
from process_data import analyze_log


class InputTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.texts = review.blind_texts(load_pilot()[0])
        self.template = review.form(self.texts)
        self.first = self.folder / "rater_1.csv"
        shutil.copy(ROOT / "data/pilot/rater_1.csv", self.first)

    def test_duplicate_csv_column_would_hide_an_answer(self):
        rows = self.first.read_text(encoding="utf-8-sig").splitlines()
        rows[0] += ",score"
        rows[1:] = [line + ",0" for line in rows[1:]]
        self.first.write_text("\n".join(rows))
        with self.assertRaisesRegex(ValueError, "duplicate CSV"):
            review.read_answers(self.first, self.template)

    def test_empty_broken_and_incomplete_csv(self):
        for content in ("", "id,score", 'id,media,text,fact,score,critical\n"bad', "score;score"):
            self.first.write_text(content)
            with self.subTest(content=content), self.assertRaises((ValueError, csv.Error)):
                review.read_answers(self.first, self.template)

    def test_identical_answers_in_reverse_order_warn_but_still_score(self):
        lines = self.first.read_text(encoding="utf-8-sig").splitlines()
        second = self.folder / "rater_2.csv"
        second.write_text("\n".join([lines[0], *reversed(lines[1:])]))
        with self.assertWarnsRegex(UserWarning, "Identical ratings"):
            review.score(self.texts, self.folder)
        with (self.folder / "agreement.csv").open() as stream:
            self.assertEqual([float(r["agreement_pct"]) for r in csv.DictReader(stream)], [100] * 3)

    def test_failed_review_does_not_leave_old_tables_or_plots(self):
        for name in review.EXPORTS:
            (self.folder / name).write_text("previous run")
        before = self.first.read_bytes()
        result = subprocess.run(
            [sys.executable, ROOT / "src/review.py", "score", "--folder", self.folder],
            text=True, capture_output=True,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("rater_2.csv", result.stderr)
        self.assertFalse(any((self.folder / name).exists() for name in review.EXPORTS))
        self.assertEqual(self.first.read_bytes(), before)

    def test_corrupt_input_invalidates_old_benchmark(self):
        config = self.folder / "configs/config.json"
        config.parent.mkdir()
        settings = read_json(ROOT / "configs/config.json")
        settings["data_path"] = "input.jsonl"
        config.write_text(json.dumps(settings))
        source = self.folder / settings["data_path"]
        shutil.copy(ROOT / "data/sample/annotations.jsonl", source)
        run(config)
        source.write_text('{}\n{"truncated":')
        with self.assertRaisesRegex(ValueError, "line 2"):
            run(config)
        output = self.folder / settings["output_dir"]
        self.assertFalse((output / "summary.csv").exists())
        self.assertTrue((output / "summary.csv.stale").exists())

    def test_incomplete_log_and_empty_plot(self):
        rows = (ROOT / "data/raw/load_run.jsonl").read_text().splitlines()
        path = self.folder / "short.jsonl"
        path.write_text(rows[0] + "\n" + rows[11])
        with self.assertRaisesRegex(ValueError, "Missing iterations"):
            analyze_log(path, self.folder)
        with self.assertRaisesRegex(ValueError, "20 materials"):
            plot_pairs([])

    def test_failed_reproduction_quarantines_downstream_outputs(self):
        for name in ("src", "data/pilot", "configs", "docs"):
            shutil.copytree(ROOT / name, self.folder / name)
        old = self.folder / "results/review/summary.csv"
        old.parent.mkdir(parents=True)
        old.write_text("previous run")
        script = shutil.copy(ROOT / "reproduce.py", self.folder)
        (self.folder / "data/pilot/ai_run/outputs.jsonl").write_text("")
        result = subprocess.run([sys.executable, script], text=True, capture_output=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn("journal", result.stderr)
        self.assertFalse((self.folder / "results/review/summary.csv").exists())


class GenerationTests(unittest.TestCase):
    """Use local test doubles so the test suite needs no model download."""

    def test_model_loaders_use_runtime_settings(self):
        whisper, torch, transformers = MagicMock(), MagicMock(), MagicMock()
        modules = {"faster_whisper": whisper, "torch": torch, "transformers": transformers}
        with patch.dict(sys.modules, modules):
            audio = dict(device="cpu", compute_type="float32", cpu_threads=2)
            runner.load_model("audio", "audio-dir", audio)
            whisper.WhisperModel.assert_called_once_with("audio-dir", local_files_only=True, **audio)
            image = dict(device="cpu", dtype="float16", torch_threads=2, prompt="A picture of")
            runner.load_model("image", "image-dir", image)
            torch.set_num_threads.assert_called_once_with(2)
            model = transformers.BlipForConditionalGeneration.from_pretrained.return_value
            model.to.assert_called_once_with(device="cpu", dtype=torch.float16)

    def test_empty_and_failed_generations_keep_a_journal_and_exit_nonzero(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            for name in ("model.bin", "pytorch_model.bin"):
                (folder / name).write_bytes(b"test")
            out = folder / "run"
            argv = ["runner", "--audio-model-dir", temp, "--image-model-dir", temp,
                    "--output-dir", str(out)]
            outputs = [(" ", {}), RuntimeError("decode failed")] + [("ok", {})] * 18
            log = io.StringIO()
            with (
                patch.object(sys, "argv", argv),
                patch.dict(sys.modules, {"torch": MagicMock()}),
                patch.object(runner, "version", return_value="test"),
                patch.object(runner, "load_model", return_value=(None, None)),
                patch.object(runner, "generate", side_effect=outputs),
                redirect_stdout(log), redirect_stderr(log), self.assertRaises(SystemExit) as error,
            ):
                runner.main()
            self.assertEqual(error.exception.code, 1)
            self.assertIn("18 successful, 2 failed", log.getvalue())
            meta = read_json(out / "run_metadata.json")
            self.assertEqual(meta["summary"], dict(success=18, failed=2, unattempted=0))
            self.assertEqual(meta["outputs_sha256"], sha256(out / "outputs.jsonl"))
            rows = read_jsonl(out / "outputs.jsonl")
            self.assertEqual(len(rows), 20)
            self.assertIn("Empty", rows[0]["error"])
            self.assertIn("decode failed", rows[1]["error"])

    def test_setup_failure_is_not_a_generation_attempt(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "run"
            result = subprocess.run(
                [sys.executable, ROOT / "src/run_pilot_models.py", "--audio-model-dir", temp,
                 "--image-model-dir", temp, "--output-dir", out], capture_output=True,
            )
            self.assertEqual(result.returncode, 1)
            meta = read_json(out / "run_metadata.json")
            self.assertEqual(meta["status"], "incomplete")
            self.assertEqual(meta["summary"], dict(success=0, failed=0, unattempted=20))
