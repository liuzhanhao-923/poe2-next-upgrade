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
