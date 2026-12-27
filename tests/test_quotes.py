import pathlib,sys,unittest,tempfile,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from quotes import convert

class TestPrices(unittest.TestCase):
    def test_import(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/"offers.json"
            meta={"market":"demo","league":"test","units":{"divine":"D"},
                  "groups":[{"file":f.name,"observed":"2026-01-01T11:00:00Z","item":"staff"}]}
            one={"listing":{"price":{"amount":4,"type":"~price","currency":"divine"},
                            "account":{"name":"synthetic-private"}}}
            f.write_text(json.dumps({"result":[one,one,dict(one,item={"stackSize":3}),
                                                dict(one,item={"league":"other"})]}))
            x=list(convert(meta,f.parent))
            self.assertEqual(len(x),2)
            self.assertEqual(x[0],x[1])
            self.assertNotIn("synthetic-private",str(x))
            self.assertEqual(x[0][-2:],[4,"D"])
