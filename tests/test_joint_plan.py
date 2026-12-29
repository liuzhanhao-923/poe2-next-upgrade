import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import allocation
import synergy
from bridge_report import convert

def example(name):
    return json.loads((ROOT / "examples" / (name + ".json")).read_text(encoding="utf8"))

class JointPlan(unittest.TestCase):
    def test_bridge(self):
        m = example("wall-cases")
        data = {"builds":[{"skill":"Bow","parts":{"Beam":{"summary":{
            "Average Damage":str(i),"MH Average Hit":"99"}}}} for i in range(1,5)]}
        args = [m,data,["cold","ring","ring+cold","base"],"Bow","Beam","Average Damage"]
        r = convert(*args)
        self.assertEqual((r["rows"][0]["id"],r["rows"][0]["value"]),("cold",1))
        with self.assertRaises(ValueError):
            convert(*args[:-1],"Skill Average Hit")
        with self.assertRaises(ValueError):
            convert(*args[:2],["cold"]*4,*args[3:])

    def test_payment(self):
        data = example("archer")
        both = data["alternatives"][-1]
        both["payments"] = [
            dict(id="bow", modules=["hit","clear"], use={"D":10}),
            dict(id="ring", modules=["hit"], use={"D":2})]
        result = allocation.analyze(data)
        self.assertEqual(result["rows"][both["name"]]["shared"], {"bow":["hit","clear"]})
        self.assertEqual(result["choice"], "原装")
        both["payments"].append(both["payments"][0])
        with self.assertRaises(ValueError):
            allocation.analyze(data)
        both["payments"].pop()
        both["use"]["D"] = 22
        with self.assertRaises(ValueError):
            allocation.analyze(data)

    def test_phases_and_independence(self):
        data = example("wall-cases")
        def run(report):
            return synergy.analyze(data,report,["ring","cold"])
        self.assertAlmostEqual(run(example("wall-normal"))["by_option"]["ring"]["last_pct"],0)
        r = run(example("wall-infused"))
        self.assertAlmostEqual(r["gain_pct"],29.9,places=1)
        self.assertAlmostEqual(r["by_option"]["ring"]["shapley_pp"],r["gain_pct"]/2)
        test = example("wall-normal")
        for row,value in zip(test["rows"],[100,110,120,132]):
            row["value"] = value
        joint = run(test)["terms"][-1]
        self.assertAlmostEqual(joint["interaction_pp"],2)
        self.assertAlmostEqual(joint["extra_vs_product_pct"],0)
