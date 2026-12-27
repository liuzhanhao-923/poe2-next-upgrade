import json, csv, unittest, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from plan import evaluate, price_book
from scale import compare

class TestRanking(unittest.TestCase):
    def setUp(self):
        self.c=json.loads((ROOT/"examples/case.json").read_text(encoding="utf8"))
        with (ROOT/"examples/quotes.csv").open(encoding="utf8") as f:
            self.q=list(csv.DictReader(f))

    def test_budget(self):
        r=evaluate(self.c,self.q)
        self.assertEqual((r["value_pick"],r["max_pick"]),("gem","ring+boots"))
        rows={c['id']:c for c in r['rows']}
        self.assertEqual(rows["staff"]["hours"],2)
        self.assertEqual(rows["ring"]["status"],"不可推荐")
        self.assertEqual(rows["jewel"]["status"],"待核价")
        self.assertEqual(rows["ring+boots"]["cost"],4)

    def test_exact_budget(self):
        self.c["budget"]=0.3
        self.c["candidates"][2]["fixed"]=0.1
        for row in self.q:
            if row["item"]=="gem":
                row.update(price=0.2,unit="D")
        self.assertEqual(evaluate(self.c,self.q)["value_pick"],"gem")

    def test_filter(self):
        q=self.q[0]
        extra=[dict(q,seller_key="other",**v) for v in
               [dict(time="2025-01-01T11:00:00Z"),dict(league="old"),dict(market="old"),
                dict(unit="new"),dict(time="2030-01-01T11:00:00Z")]]
        self.assertEqual(price_book(self.c,self.q+extra+self.q),price_book(self.c,self.q))

    def test_missing(self):
        self.c["candidates"][2]["stats"].pop("spirit")
        self.assertEqual(evaluate(self.c,self.q)["value_pick"],"ring+boots")
        self.c["mode"]="ssf"
        r=evaluate(self.c,[])
        self.assertEqual(r["rows"][0]["id"],"staff")
        self.assertIsNone(r["max_pick"])

    def test_marginal(self):
        m={"cases":[dict(id=k,options=k.split("+") if k!="base" else [],slots=["Ring 1"])
                    for k in ["base","a","b","a+b"]]}
        v={"metric":"DPS","rows":[dict(id=c["id"],value=n) for c,n in zip(m["cases"],[100,115,125,125])]}
        effects,draft=compare(m,v)
        self.assertAlmostEqual(effects["a"]["median"],7.5)
        self.assertEqual(effects["a"]["minimum"],0)
        self.assertFalse(draft["base"]["verified"])
        self.assertEqual(draft["candidates"][-1]["items"],["a","b"])

if __name__=="__main__":
    unittest.main()
