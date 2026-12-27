import json
from pathlib import Path
import sys
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from estimate import calibrate, estimate


class TestEstimate(unittest.TestCase):
    def setUp(self):
        x=json.loads((ROOT/"examples/ice-study.json").read_text(encoding="utf-8"))
        self.c=x["cases"]
        self.r=calibrate(x["routes"])

    def test_weighted(self):
        self.assertAlmostEqual(self.r["median"],.015)
        r=estimate(self.c[1],self.r)
        self.assertAlmostEqual(r["gain_pct"][0],1.08333333)
        self.assertAlmostEqual(r["equivalent_points"][0],.72)
        self.assertNotIn("equivalent_points",estimate(self.c[0],self.r))

    def test_conditional(self):
        r=estimate(self.c[2])
        self.assertAlmostEqual(r["break_even_coverage"],2/3)
        self.assertLess(r["gain_pct"][0],0)
        self.assertGreater(r["gain_pct"][1],0)
        self.assertNotIn("gain_pct",estimate(self.c[3]))

    def test_guards(self):
        self.c[1]["fixed_counts"]=False
        with self.assertRaises(ValueError):
            estimate(self.c[1])
        self.c[2]["changes"].append(dict(self.c[2]["changes"][0],source="其他",share=1))
        with self.assertRaises(ValueError):
            estimate(self.c[2])
