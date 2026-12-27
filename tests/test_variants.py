import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import variants as v

PLAYER = """<PathOfBuilding2><Build level="90" accountName="secret"><PlayerStat/></Build>
<Notes>secret</Notes><Tree activeSpec="2"><Spec nodes="3"/><Spec nodes="4"/></Tree>
<Items activeItemSet="2">
<Item id="1">Rarity: NORMAL
Sapphire Ring
Unique ID: secret</Item>
<Item id="2">Rarity: NORMAL
Iron Ring</Item>
<Item id="3">secret</Item>
<ItemSet id="1"><Slot name="Ring 1" itemId="3"/></ItemSet>
<ItemSet id="2"><Slot name="Ring 1" itemId="1"/><Slot name="Ring 2" itemId="2"/></ItemSet>
</Items></PathOfBuilding2>"""


class Variants(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.p = Path(d.name)
        self.xml = self.p / "player.xml"
        self.xml.write_text(PLAYER,encoding="utf-8")
        self.options = self.p / "options.json"
        self.out = self.p / "output"
        self.r = {"id":"a", "slots":{"Ring 1":"Rarity: NORMAL\nGold Ring"}}
        self.s = {"id":"b", "slots":{"Ring 2":"Rarity: NORMAL\nRuby Ring"}}

    def make(self, groups, limit=64):
        self.options.write_text(json.dumps({"groups":groups}),encoding="utf-8")
        return v.generate(self.xml,self.options,self.out,limit)

    def test_grid(self):
        rows = self.make([[self.r],[self.s]])
        self.assertEqual({x["id"] for x in rows},{"base","a","b","a+b"})
        t = v.load_player(self.out/"a+b.txt")
        self.assertEqual(t.find("Tree/Spec").get("nodes"),"4")
        self.assertEqual(t.find("Tree").get("activeSpec"),"1")
        self.assertNotIn("secret",v.ET.tostring(t,encoding="unicode"))
        self.assertIsNone(t.find(".//PlayerStat"))
        self.assertIn("Gold Ring",t.find('.//Item[@id="1"]').text)
        self.assertIn("Ruby Ring",t.find('.//Item[@id="2"]').text)
        self.assertIn("Iron Ring",v.load_player(self.out/"a.txt").find('.//Item[@id="2"]').text)
        self.assertEqual(self.xml.read_text(encoding="utf-8"), PLAYER)
        with self.assertRaises(ValueError):
            self.make([[self.r]])

    def test_conflicts(self):
        for bad in [[[self.r],[dict(self.r,id="x")]],[[dict(self.r,id="../bad")]],
                    [[dict(self.r,slots={"Ring 1":"Rarity: RARE\nA\nB\n{desecrated}x\n{desecrated}y"})]],
                    [[dict(self.r,slots={"Ring 1":"Rarity: UNIQUE\nA\nB\nGrants Skill: Level 1 Foo"})]],
                    [[self.r],[self.s]]]:
            with self.assertRaises(ValueError):
                self.make(bad,2)
            self.assertFalse(self.out.exists())

    def test_linked(self):
        self.assertEqual(len(self.make([[dict(self.r,slots={**self.r["slots"],**self.s["slots"]}),self.s]])),3)
        self.assertEqual(len(v.load_player(self.out/"a.txt").findall("Items/Item")),2)

    def test_external_slots_require_full_build(self):
        for slot, mod in [("Helmet", "{enchant}Allocates Zarokh's Gift"),
                          ("Amulet", "{enchant}Allocates Augmented Flesh"),
                          ("Ring 1", "{implicit}Grants 1 additional Skill Slot"),
                          ("Amulet", "Allocates 2 Sinister Jewel sockets")]:
            for removing in (False, True):
                with self.subTest(slot=slot, mod=mod, removing=removing):
                    base = PLAYER.replace("Ring 1", slot)
                    if removing:
                        base = base.replace("Unique ID: secret", mod)
                    self.xml.write_text(base, encoding="utf-8")
                    new = "Rarity: NORMAL\nTest Base" + ("" if removing else "\n" + mod)
                    with self.assertRaisesRegex(ValueError, "完整变体"):
                        self.make([[dict(self.r, slots={slot: new})]])
                    self.assertFalse(self.out.exists())

    def test_unchanged_external_slots_and_regular_runes(self):
        base = PLAYER.replace("Ring 1", "Helmet").replace(
            "Unique ID: secret", "{enchant}Allocates Zarokh's Gift")
        self.xml.write_text(base, encoding="utf-8")
        new = "Rarity: NORMAL\nTest Helm\nSockets: S S\nRune: Raven-Touched Shard\n{enchant}Allocates Zarokh’s Gift"
        self.assertEqual(len(self.make([[dict(self.r, slots={"Helmet": new})]])), 2)


if __name__ == "__main__":
    unittest.main()
