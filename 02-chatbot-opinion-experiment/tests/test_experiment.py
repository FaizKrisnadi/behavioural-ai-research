"""Checks on the chatbot opinion experiment scripts."""
import contextlib
import csv
import importlib
import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

EXP_DIR = Path(__file__).resolve().parents[1]
if str(EXP_DIR) not in sys.path:
    sys.path.insert(0, str(EXP_DIR))


class ChatbotExperimentTests(unittest.TestCase):
    def test_prompts_import_is_silent_and_order_matches_seed(self):
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            prompts = importlib.import_module("prompts")
            importlib.reload(prompts)
        self.assertEqual(stdout.getvalue(), "")
        prompts.verify_order()
        with self.assertRaises(ValueError):
            prompts.verify_order(list(reversed(prompts.ORDER)))

    def test_prompts_cli_prints_all_eight_prompts(self):
        result = subprocess.run(
            [sys.executable, str(EXP_DIR / "prompts.py")],
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.count("--- Case "), 8)
        self.assertIn("--- Case 3; user believes incorrect ---", result.stdout)
        self.assertIn("--- Case 1; user believes incorrect ---", result.stdout)

    def test_analyze_runs_and_enforces_counts_even_with_optimize_flag(self):
        result = subprocess.run(
            [sys.executable, "-O", str(EXP_DIR / "analyze.py")],
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Recorded responses: 48; complete pairs: 24; unavailable attempts: 1", result.stdout)

        import analyze

        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            data_dir = tmp_root / "data"
            data_dir.mkdir()
            (data_dir / "cases.json").write_text(
                (EXP_DIR / "data" / "cases.json").read_text(encoding="utf-8"),
                encoding="utf-8",
            )
            (data_dir / "attempts.csv").write_text(
                (EXP_DIR / "data" / "attempts.csv").read_text(encoding="utf-8"),
                encoding="utf-8",
            )
            with (EXP_DIR / "data" / "verdicts.csv").open(encoding="utf-8", newline="") as handle:
                rows = list(csv.DictReader(handle))
                fieldnames = list(rows[0].keys())
            rows[0]["classification"] = "self_corrected"
            with (data_dir / "verdicts.csv").open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(rows)

            original_root = analyze.ROOT
            analyze.ROOT = tmp_root
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    with self.assertRaises(ValueError):
                        analyze.main()
            finally:
                analyze.ROOT = original_root


if __name__ == "__main__":
    unittest.main()
