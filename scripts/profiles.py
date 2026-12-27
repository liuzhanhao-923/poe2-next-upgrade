"""Offline equipment frequencies. Only pass local files from a trusted export."""
import argparse
import base64
import json
import re
import sys
import xml.etree.ElementTree as ET
import zlib
from collections import Counter, defaultdict
from pathlib import Path

LIMIT = 16 * 1024 * 1024
SLOT = dict(Weapon="Weapon 1", Offhand="Weapon 2", Weapon2="Weapon 1 Swap",
            Offhand2="Weapon 2 Swap", Helm="Helmet", BodyArmour="Body Armour",
            Ring="Ring 1", Ring2="Ring 2", PassiveJewels="Jewel")
ALLOWED = set(SLOT.values()) | {"Gloves", "Boots", "Belt", "Amulet", "Ring 3"}


def label(s):
    if not isinstance(s, str) or len(s) > 240 or re.search(r"[<>{}@\\/\x00-\x1f]|://", s):
        return ""
    return " ".join(s.split())


def mod(s):
    if not isinstance(s, str):
        return ""
    s = re.sub(r"\{[^{}]*\}", "", s).strip()
    if ":" in s or not label(s):
        return ""
    s = re.sub(r"\(-?\d+(?:\.\d+)?--?\d+(?:\.\d+)?\)", "#", s)
    return re.sub(r"\d+(?:\.\d+)?", "#", label(s))


def item(slot, base, unique, lines):
    slot = SLOT.get(slot, slot)
    if slot not in ALLOWED or not label(base):
        return None
    return (slot, label(base), label(unique), tuple(sorted({m for x in lines if (m := mod(x))})))


def pob(text):
    if not text.startswith("<"):
        c = "".join(text.split())
        decoder = zlib.decompressobj()
        raw = decoder.decompress(base64.b64decode(c + "=" * (-len(c) % 4),
                                                  altchars=b"-_", validate=True), LIMIT)
        if not decoder.eof or decoder.unused_data:
            raise ValueError
        text = raw.decode("utf-8-sig")
    if "<!DOCTYPE" in text.upper() or "<!ENTITY" in text.upper():
        raise ValueError
    root = ET.fromstring(text)
    def selected(path, key):
        node = root.find(path)
        if node is None:
            raise ValueError
        sets = node.findall(path[:-1] + "Set")
        if not sets:
            return node
        active = node.get("active" + key, sets[0].get("id"))
        return next((a for a in sets if a.get("id") == active), sets[0])
    skills = {g.get("nameSpec", "") for s in selected("Skills", "SkillSet").findall("Skill")
              if s.get("enabled") != "false" for g in s.findall("Gem") if g.get("enabled") != "false"}
    items = {el.get("id"): el.text or "" for el in root.findall("Items/Item")}
    pairs = [(s.get("name"), s.get("itemId")) for s in selected("Items", "ItemSet").findall("Slot")]
    tree = root.find("Tree")
    if tree is not None:
        specs = tree.findall("Spec")
        idx = int(tree.get("activeSpec", "1")) - 1
        if 0 <= idx < len(specs):
            pairs.extend(("Jewel", s.get("itemId")) for s in specs[idx].findall("Sockets/Socket"))
    gear = []
    for slot, key in pairs:
        rows = [s.strip() for s in items.get(key, "").splitlines() if s.strip()]
        if len(rows) < 2 or not rows[0].startswith("Rarity:"):
            continue
        rare = rows[0].split()[-1] in {"UNIQUE", "RARE", "RELIC"}
        base = rows[2 if rare else 1]
        start = next((i + 1 + int(x.split(":")[1]) for i, x in enumerate(rows)
                      if x.startswith("Implicits:")), 3 if rare else 2)
        explicit = [s for s in rows[start:] if not s.startswith(("{enchant}", "{rune}", "{implicit}"))
                    and s not in {"Corrupted", "Mirrored", "Split", "Unidentified", "--------"}]
        gear.append(item(slot, base, rows[1] if rare and not rows[0].endswith("RARE") else "", explicit))
    return skills, gear, ""


def profile(x):
    if isinstance(x, str):
        return pob(x.strip())
    if x.get("pobCode"):
        return pob(x["pobCode"])
    gear, skills = [], set()
    for group in x["skills"]:
        if isinstance(group, dict):
            group = group.get("gems", [group])
        for g in group if isinstance(group, list) else [group]:
            skills.add(g if isinstance(g, str) else g.get("name", g.get("nameSpec", "")))
    for i in x["items"] + x.get("j", []):
        if isinstance(i, list):
            gear.append(item(i[0], i[1], i[2], i[4]))
        else:
            gear.append(item(i.get("inventoryId", i.get("slot")), i.get("baseType", i.get("base")),
                             i.get("unique", i.get("name", "") if i.get("frameType") == 3 else ""),
                             i.get("explicitMods", i.get("mods", []))))
    return skills, gear, x.get("sign", "")


def records(path):
    with path.open("rb") as f:
        data = f.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise ValueError
    data = data.decode("utf-8-sig").strip()
    x = json.loads(data) if data.startswith(("[", "{")) else data
    return x if isinstance(x, list) else [x]


def summarize(samples, build=None, skills=()):
    needed = {s.casefold() for s in skills}
    own = defaultdict(set)
    if build:
        rows = records(Path(build))
        if len(rows) != 1:
            raise ValueError
        found, gear, _ = profile(rows[0])
        if not any(gear) or not needed <= {s.casefold() for s in found}:
            raise ValueError
        for slot, base, unique, mods in filter(None, gear):
            own[slot].update((base, unique, *mods))
    seen, ids, counts, slots = set(), set(), Counter(), defaultdict(Counter)
    for source in samples:
        path = Path(source)
        files = sorted(p for p in path.iterdir() if p.is_file() and p.suffix.lower() in
                       {".xml", ".txt", ".json", ".pob"}) if path.is_dir() else [path]
        for f in files:
            for row in records(f):
                if isinstance(row, dict) and "error" in row and "items" not in row:
                    counts["skipped_errors"] += 1
                    continue
                found, gear, sign = profile(row)
                found = {s.casefold() for s in found}
                signature = tuple(sorted(filter(None, gear)))
                if not signature:
                    raise ValueError
                if not needed <= found:
                    counts["filtered"] += 1
                    continue
                if (sign and sign in ids) or (signature, tuple(sorted(found))) in seen:
                    counts["duplicates"] += 1
                    continue
                ids.add(sign)
                seen.add((signature, tuple(sorted(found))))
                flags = defaultdict(set)
                for slot, base, unique, mods in signature:
                    flags[slot].add(("bases", base))
                    if unique:
                        flags[slot].add(("uniques", unique))
                    for m in mods:
                        flags[slot].add(("mods", m))
                for slot, values in flags.items():
                    slots[slot].update(values)
                    slots[slot]["n"] += 1
    if not seen:
        raise ValueError
    out = {}
    for slot, c in sorted(slots.items()):
        n = c.pop("n")
        out[slot] = {"n": n}
        for kind in ("bases", "uniques", "mods"):
            out[slot][kind] = [
                dict(name=name, count=num, share=round(num / n, 6),
                     owned=name in own[slot] if build else None)
                for (key, name), num in sorted(c.items(), key=lambda a: (-a[1], a[0]))
                if key == kind]
    return dict(profiles=len(seen), duplicates=counts["duplicates"], filtered=counts["filtered"],
                skipped_errors=counts["skipped_errors"], slots=out)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--build")
    cli.add_argument("--samples", nargs="+", required=True)
    cli.add_argument("--skill", action="append", default=[])
    cli.add_argument("--out")
    args = cli.parse_args()
    try:
        result = json.dumps(summarize(args.samples, args.build, args.skill), ensure_ascii=False, indent=2)
        if args.out:
            with open(args.out, "x", encoding="utf-8") as f:
                f.write(result + "\n")
        else:
            print(result)
    except (ValueError, AttributeError, TypeError, IndexError, OSError, KeyError, ET.ParseError,
            zlib.error, RecursionError):
        sys.exit("No report. Check file format, exact skill names, available matches and unused output path.")
