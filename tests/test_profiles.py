import base64
import json
from pathlib import Path
import sys
import tempfile
import unittest
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from profiles import summarize, pob

XML = """<PathOfBuilding><Build accountName="PRIVATE"/>
<Skills activeSkillSet="2"><SkillSet id="1"/><SkillSet id="2">
<Skill><Gem nameSpec="Ice Nova"/><Gem nameSpec="Spark" enabled="false"/></Skill>
</SkillSet></Skills><Items activeItemSet="1"><Item id="7">
Rarity: RARE
PRIVATE
Gold Ring
Implicits: 1
15% increased Rarity
{tags:speed}{suffix}(13-16)% increased Cast Speed
</Item><ItemSet id="1"><Slot name="Ring 1" itemId="7"/></ItemSet></Items>
<Notes>PRIVATE</Notes></PathOfBuilding>"""


class Profiles(unittest.TestCase):
    def test_input(self):
        code = base64.urlsafe_b64encode(zlib.compress(XML.encode())).decode().rstrip("=")
        self.assertEqual(pob(XML), pob(code))
        self.assertEqual(pob(XML)[0], {"Ice Nova"})
        with self.assertRaises(ValueError):
            pob("<!DOCTYPE x>" + XML)
        with self.assertRaises(ValueError):
            pob(code[:12])

    def test_layers(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "p.json"
            head = ["Helm", "Crown", "", ["Allocates A"], [], ["Bonus"], 80, ["Shard","Legacy"]]
            am = ["Amulet","Neck","",["Allocates B"],[],[],80,[]]
            a = dict(skills=["Spark"], items=[head,am])
            b = dict(a, items=[head[:-1]+[["Legacy"]],am])
            p.write_text(json.dumps([a,b,dict(a,sign="A"),dict(a,sign="B")]))
            v = summarize([p])
            self.assertEqual(v["profiles"],3)
            self.assertEqual(v["helmet_amulet_pairs"],[dict(helmet=("A",), amulet=("B",), count=3)])
            h = v["slots"]["Helmet"]
            self.assertEqual((len(h["layouts"]), h["observed"]["socket_count"]), (2,0))
            self.assertEqual(h["rune_effects"][0]["count"],3)
            p.write_text(json.dumps(dict(skills=[],items=[dict(inventoryId="Helm",baseType="Crown",
                sockets=[{},{}],socketedItems=[dict(baseType="Shard")], enchantMods=["Allocates B"])])))
            h = summarize([p])["slots"]["Helmet"]
            self.assertEqual(h["socket_count"][0]["name"], "2")
            self.assertEqual(h["inserts"][0]["name"], "Shard")

    def test_xml_layers(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "p.xml"
            src = XML.replace("Ring 1","Helmet").replace("Implicits: 1",
                "Sockets: S S\nRune: Shard\nRune: Legacy\n{enchant}Allocates A\n{rune}Bonus\nImplicits: 1")
            p.write_text(src)
            h = summarize([p])["slots"]["Helmet"]
            self.assertEqual(h["anoints"][0]["name"],"A")
            self.assertEqual(len(h["inserts"]),2)
            self.assertEqual(h["socket_count"][0]["name"],"2")

    def test_summary(self):
        with tempfile.TemporaryDirectory() as d:
            me = Path(d) / "me.xml"
            me.write_text(XML, encoding="utf-8")
            other = Path(d) / "sample.json"
            row = dict(sign="PRIVATE", skills=[["Ice Nova"]],
                       items=[["Ring", "Gold Ring", "", [], ["9% increased Cast Speed"] * 2]])
            other.write_text(json.dumps([row, row, dict(row, skills=["Spark"]),
                                         {"error": "PRIVATE"}]), encoding="utf-8")
            a = summarize([other, me], me, ["Ice Nova"])
            self.assertEqual((a["profiles"], a["duplicates"], a["filtered"], a["skipped_errors"]),
                             (1, 2, 1, 1))
            self.assertNotIn("PRIVATE", json.dumps(a))
            self.assertEqual(a["slots"]["Ring 1"]["mods"], [
                dict(name="#% increased Cast Speed", count=1, share=1.0, owned=True)])
            with self.assertRaises(ValueError):
                summarize([other], me, ["Spark"])


if __name__ == "__main__":
    unittest.main()
