from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from frontier import analyze


def case():
    return json.loads((ROOT / "examples/allocation.json").read_text(encoding="utf8"))


class TestFrontier(unittest.TestCase):
    def test_guards_and_threshold(self):
        data = case()
        self.assertEqual(analyze(data)["frontier"], ["冰电风暴"])
        data.update(protect=[], min_gain_pct=5, max_loss_pct=6)
        self.assertEqual(analyze(data)["choice"], "Brain Freeze＋永恒灌注")
        data["min_gain_pct"] = 6
        out = analyze(data)
        self.assertEqual(out["choice"], "冰电风暴")
        self.assertEqual(out["best"], "Brain Freeze＋永恒灌注")
        self.assertEqual(out["frontier"], [out["choice"], out["best"]])
        self.assertEqual(out["dominated_by"]["触发伤害＋智慧"], out["frontier"])
        self.assertNotIn("原版另加永恒灌注", out["dominated_by"])
        data["max_loss_pct"] = 0
        self.assertEqual(analyze(data)["frontier"], ["冰电风暴"])

    def test_ties_savings_and_lower_defense(self):
        data = case()
        data["protect"] = []
        original = data["current"]
        a, b, c = [deepcopy(original) for _ in range(3)]
        a["name"], b["name"], c["name"] = "a", "b", "c"
        b["defense"]["减冰缓"] -= 1
        b["use"]["常驻"] -= 1
        c["verified"] = False
        c["scores"]["普通王"] *= 10
        data["alternatives"] = [a, b, c]
        self.assertEqual(analyze(data)["frontier"], [original["name"], "a", "b"])
        b["defense"] = original["defense"].copy()
        out = analyze(data)
        self.assertEqual(out["frontier"], ["b"])
        self.assertEqual(out["choice"], original["name"])
        self.assertEqual(out["dominated_by"], {original["name"]: ["b"], "a": ["b"]})

    def test_no_valid_build(self):
        data = case()
        data["minimum"]["护盾"] = 99999
        out = analyze(data)
        self.assertEqual(out["frontier"], [])
        self.assertEqual(out["dominated_by"], {})
        self.assertIsNone(out["choice"])

    def test_cli(self):
        p = subprocess.run([sys.executable, "-X", "utf8", "-B", "scripts/frontier.py",
                            "examples/allocation.json", "--json"], cwd=ROOT,
                           check=True, capture_output=True)
        self.assertEqual(json.loads(p.stdout), analyze(case()))
