import itertools
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from synergy import analyze


def fixture():
    # A +10, B -5, C 0, AB +15, AC +10, BC -5, ABC +5 over baseline 100.
    scores = dict(base=100, A=110, B=95, C=100, AB=120, AC=120, BC=90, ABC=130)
    return ({"cases": [{"id": k, "options": [] if k == "base" else list(k)} for k in scores]},
            {"metric": "score", "rows": [{"id": k, "value": v} for k, v in scores.items()]})


class SynergyTests(unittest.TestCase):
    def test_pair_uses_different_denominators(self):
        m, r = fixture()
        r["rows"].reverse()
        result = analyze(m, r, ["B", "A"])
        self.assertAlmostEqual(result["terms"][-1]["interaction_pp"], 15)
        b = result["by_option"]["B"]
        self.assertAlmostEqual(b["alone_pct"], -5)
        self.assertAlmostEqual(b["shapley_pp"], 2.5)
        self.assertAlmostEqual(b["last_pct"], 10 / 110 * 100)

    def test_three_all_orders(self):
        m, r = fixture()
        for order in itertools.permutations("ABC"):
            result = analyze(m, r, order)
            self.assertAlmostEqual(result["terms"][-1]["interaction_pp"], 5)
            self.assertAlmostEqual(sum(t["interaction_pp"] for t in result["terms"]), 30)
            self.assertAlmostEqual(sum(x["shapley_pp"] for x in result["by_option"].values()), 30)
            self.assertAlmostEqual(result["by_option"]["C"]["shapley_pp"], 2.5 + 5 / 3)

    def test_missing_and_duplicate(self):
        for field in ("cases", "rows"):
            m, r = fixture()
            records = (m if field == "cases" else r)[field]
            records.append(records[-1])
            with self.assertRaises(ValueError):
                analyze(m, r, ["A", "B"])
            del records[-2:]
            with self.assertRaises(ValueError):
                analyze(m, r, ["A", "B", "C"])
        m, r = fixture()
        m["cases"][4]["options"] = ["C", "A"]
        with self.assertRaises(ValueError):
            analyze(m, r, ["A", "B"])
        m, r = fixture()
        del m["cases"][2], r["rows"][2]
        with self.assertRaisesRegex(ValueError, "缺少对照 B"):
            analyze(m, r, ["A", "B", "C"])

    def test_invalid_inputs(self):
        for opts in (None, ["A"], ["A", "A"], ["B", "base"], ["A", "B", "C", "D"]):
            with self.assertRaises(ValueError):
                analyze(*fixture(), opts)
        for bad in (True, 0, None, -3, "NaN", "inf", {}, []):
            m, r = fixture()
            r["rows"][1]["value"] = bad
            with self.assertRaises(ValueError):
                analyze(m, r, ["A", "B"])
