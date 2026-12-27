import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from estimate import estimate


class Decisions(unittest.TestCase):
    def test_examples(self):
        cases = json.loads((ROOT / "examples/decisions.json").read_text(encoding="utf8"))["cases"]
        hit, direct, dot, minions, combo = map(estimate, cases)
        self.assertEqual(hit["gain_pct"], [12, 12])
        self.assertEqual(direct["gain_pct"], [6, 6])
        self.assertEqual(dot["gain_pct"], [8, 8])
        self.assertEqual(minions["gain_pct"], [6, 12])
        self.assertAlmostEqual(minions["break_even_coverage"], 0.6)
        self.assertNotIn("gain_pct", combo)
