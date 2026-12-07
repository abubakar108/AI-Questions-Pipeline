"""Tests for analysis.py on synthetic rows.  Run:  python -m unittest test_analysis -v"""
import csv
import tempfile
import unittest
from pathlib import Path

import analysis as A

COLS = ["question_no", "question", "platform", "read_time_pkt", "logged_out (Y/N)", "bilnow_named (Y/N)",
        "bilnow_position", "firms_named", "cited_domains", "notes"]


def row(q, p, named, pos="", firms="", doms="", notes="auto-read"):
    return dict(zip(COLS, [str(q), f"Question {q}?", p, "2026-12-07 19:00", "Y", named, pos, firms, doms, notes]))


FIRMS = {"CureMD": ["curemd"], "Tebra": ["tebra", "kareo"], "Invensis": ["invensis"]}

ROWS = [
    row(1, "ChatGPT", "N", firms="CureMD; Tebra", doms="g2.com; www.curemd.com; healthnewsdaily.com"),
    row(1, "Copilot", "Y", "1", "BilNow; CureMD", "bilnow.com"),
    row(2, "ChatGPT", "N", firms="Tebra", doms="g2.com; reddit.com"),
    row(2, "Copilot", "Y", "6", "Tebra; CureMD; A; B; C; BilNow", "invensis.net"),
    row(3, "ChatGPT", "N", firms="Tebra", doms="bilnow.com", notes="auto-read; BilNow cited as a source only, not named"),
    row(3, "Copilot", "N", firms="CureMD", doms=""),
    row(4, "ChatGPT", "N", notes="auto-read; no AI Overview shown for this search"),
    row(4, "Copilot", "", notes="not readable (sign-in required)"),
]


class Classify(unittest.TestCase):
    def test_types(self):
        self.assertEqual(A.classify("www.g2.com", FIRMS), ("directory", ""))
        self.assertEqual(A.classify("curemd.com", FIRMS), ("competitor", "CureMD"))
        self.assertEqual(A.classify("invensis.net", FIRMS), ("competitor", "Invensis"))
        self.assertEqual(A.classify("reddit.com", FIRMS), ("community", ""))
        self.assertEqual(A.classify("gemini.google", FIRMS), ("platform", ""))
        self.assertEqual(A.classify("bilnow.com", FIRMS), ("bilnow", ""))
        self.assertEqual(A.classify("somebillingblog.com", FIRMS), ("vendor", ""))
        self.assertEqual(A.classify("healthcarereaders.com", FIRMS), ("publisher", ""))


class Rows(unittest.TestCase):
    def test_results(self):
        got = [A.result_of(r) for r in ROWS]
        self.assertEqual(got, ["Gap", "Win", "Gap", "Named, buried", "Cited only", "Gap",
                               "No AI answer", "Not readable"])

    def test_gap_reasons_and_fixes(self):
        a = A.analyse_row(ROWS[0], FIRMS)
        why = " ".join(a["reasons"])
        self.assertIn("g2.com", why)
        self.assertIn("CureMD", why)
        self.assertIn("healthnewsdaily.com", why)
        types = {t for t, _, _ in a["fixes"]}
        self.assertEqual(types, {"Listing", "Pitch", "Page"})

    def test_no_sources(self):
        a = A.analyse_row(ROWS[5], FIRMS)
        self.assertIn("memory", a["reasons"][0])

    def test_skipped_rows_have_no_fixes(self):
        for r in ROWS[6:]:
            self.assertEqual(A.analyse_row(r, FIRMS)["fixes"], [])


class Tables(unittest.TestCase):
    def test_build(self):
        t = A.build(ROWS, FIRMS)
        summary = {r[0]: r for r in t["summary"]}
        self.assertEqual(summary["Copilot"][1], 2)          # named (win + buried)
        self.assertEqual(summary["ChatGPT"][6], 2)          # gaps
        top = t["actions"][0]
        self.assertEqual((top[1], top[2], top[4]), ("Listing", "g2.com", 2))
        comp = {r[0]: r for r in t["competitors"]}
        self.assertEqual(comp["Tebra"][1], 3)               # named where BilNow missing
        self.assertEqual(comp["CureMD"][4], 1)              # own site cited once
        self.assertNotIn("BilNow", comp)                    # BilNow is never its own competitor

    def test_same_fix_counted_once_per_answer(self):
        r = row(9, "ChatGPT", "N", firms="CureMD", doms="bilnow.com; curemd.com",
                notes="auto-read; BilNow cited as a source only, not named")
        t = A.build([r], FIRMS)
        pages = [a for a in t["actions"] if a[1] == "Page"]
        self.assertEqual([a[4] for a in pages], [1])

    def test_files_written(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "ai-reach-test-07dec.csv"
            with open(src, "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=COLS)
                w.writeheader()
                w.writerows(ROWS)
            out = A.write_analysis(src)
            self.assertTrue(out and all(Path(p).exists() for p in out))


if __name__ == "__main__":
    unittest.main()
