import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from strategy import analyze


class StrategyTest(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT/"examples/strategy.json").read_text(encoding="utf8"))
        self.case = self.data["alternatives"][0]["scenes"]["普通王"]

    def test_costs_and_paired_delta(self):
        result = analyze(self.data)
        row = result["comparison"]["换杖和戒指"]["普通王"]
        self.assertEqual(row["score"], 110)
        self.assertAlmostEqual(row["paired_se"], 1/3**.5)
        self.assertEqual(result["plan"]["choice"], "换杖和戒指")
        self.data["limits"]["预算"] = 4
        self.assertEqual(analyze(self.data)["plan"]["choice"], "原装")

    def test_no_ceiling_in_ranking(self):
        self.case["held_out"] = dict.fromkeys("3456", 98)
        self.assertEqual(analyze(self.data)["plan"]["choice"], "原装")

    def test_pilot_only(self):
        self.case["selected"] = "低蓝喝药"
        with self.assertRaises(ValueError):
            analyze(self.data)

    def test_invalid_runs(self):
        for field, value in (("pilot", [1,3]), ("test", [3,3]), ("test", [3,4,5])):
            with self.assertRaises(ValueError):
                analyze(dict(self.data, **{field:value}))
        self.case["held_out"]["4"] = float("nan")
        with self.assertRaises(ValueError):
            analyze(self.data)
