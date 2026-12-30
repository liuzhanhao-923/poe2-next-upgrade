from pathlib import Path
import json
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from allocation import analyze


def case(name="allocation"):
    return json.loads((ROOT / "examples" / (name+".json")).read_text(encoding="utf8"))


class TestAllocation(unittest.TestCase):
    def test_guard_and_relax(self):
        data = case()
        result = analyze(data)
        self.assertEqual(result["choice"], "冰电风暴")
        self.assertAlmostEqual(result["relax"]["常驻"]["gain_pct"], 2.81, places=2)
        data["protect"] = []
        self.assertEqual(analyze(data)["choice"], data["alternatives"][0]["name"])
        data["min_gain_pct"] = 6
        self.assertEqual(analyze(data)["choice"], "冰电风暴")
        data.update(min_gain_pct=0, max_loss_pct=0)
        self.assertEqual(analyze(data)["choice"], "冰电风暴")

    def test_pair(self):
        data = case("archer")
        result = analyze(data)
        self.assertEqual(result["choice"], "原装")
        self.assertEqual(result["interactions"][0]["net"], 120)
        self.assertAlmostEqual(result["interactions"][0]["extra_pct"], 12.5)
        self.assertAlmostEqual(result["relax"]["D"]["gain_pct"], 8)
        data["limits"]["D"] = 12
        self.assertEqual(analyze(data)["choice"], "一起换")

    def test_missing_or_bad(self):
        for key in ("scores","defense","use"):
            data = case()
            data["alternatives"][0][key].popitem()
            with self.assertRaises(ValueError):
                analyze(data)
        data = case()
        data["minimum"]["护盾"] = 99999
        self.assertIsNone(analyze(data)["choice"])
        data = case()
        data["protect"] = []
        data["alternatives"][0]["verified"] = False
        self.assertEqual(analyze(data)["choice"], "冰电风暴")
        data["limits"]["组一"] = float("nan")
        with self.assertRaises(ValueError):
            analyze(data)
