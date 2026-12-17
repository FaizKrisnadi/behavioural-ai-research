"""Checks on invented labels; these are not thesis data."""
import csv
import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "compare_labels.py"


class ComparisonTests(unittest.TestCase):
    def run_csv(self, contents):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "labels.csv"
            path.write_text(contents, encoding="utf-8")
            return subprocess.run([sys.executable, str(SCRIPT), str(path)],
                                  text=True, capture_output=True, check=False)

    def test_disagreement_kappa_and_missing_values(self):
        # Four shared articles: 75% frame agreement, with 3/1 and 2/2
        # marginal frequencies, gives expected agreement .5 and kappa .5.
        # One stance label is missing and should be excluded only for stance.
        result = self.run_csv("article_id,model,frame,stance\n"
                              "1,A,x,p\n1,B,x,p\n2,A,x,p\n2,B,x,p\n"
                              "3,A,x,q\n3,B,y,\n4,A,y,q\n4,B,y,q\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        rows = list(csv.DictReader(io.StringIO(result.stdout)))
        self.assertEqual(rows[0]["paired_articles"], "4")
        self.assertEqual(rows[0]["agreement"], "0.750000")
        self.assertEqual(rows[0]["cohen_kappa"], "0.500000")
        self.assertEqual(rows[1]["paired_articles"], "3")
        self.assertEqual(rows[1]["agreement"], "1.000000")

    def test_duplicate_keys_rejected(self):
        result = self.run_csv("article_id,model,frame,stance\n1,A,x,p\n1,A,y,q\n1,B,x,p\n")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("duplicate", result.stderr)

    def test_constant_categories_have_undefined_kappa(self):
        result = self.run_csv("article_id,model,frame,stance\n1,A,x,p\n1,B,x,p\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(list(csv.DictReader(io.StringIO(result.stdout)))[0]["cohen_kappa"], "")

    def test_blank_and_ragged_rows_handled(self):
        for bad_csv in (
            "article_id,model,frame,stance\n   \n1,B,x,p\n",
            "article_id,model,frame,stance\n1\n1,B,x,p\n",
            "article_id,model,frame,stance\n1,A,x,p,extra\n1,B,x,p\n",
        ):
            result = self.run_csv(bad_csv)
            self.assertEqual(result.returncode, 2)
            self.assertIn("Error:", result.stderr)
            self.assertNotIn("Traceback", result.stderr)

        # Truncated optional trailing column (stance) should be treated as missing.
        result = self.run_csv("article_id,model,frame,stance\n1,A,x\n1,B,x,p\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        rows = list(csv.DictReader(io.StringIO(result.stdout)))
        self.assertEqual(rows[0]["paired_articles"], "1")
        self.assertEqual(rows[1]["paired_articles"], "0")
        self.assertEqual(rows[1]["agreement"], "")
        self.assertEqual(rows[1]["cohen_kappa"], "")

    def test_missing_columns_single_model_and_empty_csv_rejected(self):
        for bad_csv in (
            "article_id,model,frame\n1,A,x\n1,B,x\n",
            "article_id,model,frame,stance\n1,A,x,p\n",
            "article_id,model,frame,stance\n",
            "",
        ):
            result = self.run_csv(bad_csv)
            self.assertEqual(result.returncode, 2)
            self.assertIn("Error:", result.stderr)

    def test_disjoint_articles_produce_zero_overlap(self):
        result = self.run_csv("article_id,model,frame,stance\n1,A,x,p\n2,B,x,p\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        rows = list(csv.DictReader(io.StringIO(result.stdout)))
        self.assertEqual(len(rows), 2)
        for row in rows:
            self.assertEqual(row["paired_articles"], "0")
            self.assertEqual(row["agreement"], "")
            self.assertEqual(row["cohen_kappa"], "")


if __name__ == "__main__":
    unittest.main()
