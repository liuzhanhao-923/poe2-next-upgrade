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


def item(slot, base, unique, lines, *, sockets=None, inserts=None, enchants=None, effects=None):
    slot = SLOT.get(slot, slot)
    if slot not in ALLOWED or not label(base):
        return None
    def names(values):
        if values is None:
            return None
        if not isinstance(values, list):
            raise ValueError
        vals = [label(v) for v in values]
        return sorted(vals) if all(vals) else None
    if sockets is not None and (type(sockets) is not int or not 0 <= sockets <= 64):
        raise ValueError
    # Lists of embedded objects may include granted skills. Never infer capacity.
    layers = dict(socket_count=sockets, inserts=names(inserts),
                  enchants=names(enchants), rune_effects=names(effects))
    return (slot, label(base), label(unique), tuple(sorted({m for x in lines if (m := mod(x))})),
            json.dumps(layers, ensure_ascii=False, sort_keys=True))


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
        holes = next((s.partition(":")[2].strip() for s in rows if s.startswith("Sockets:")), None)
        runes = [s.partition(":")[2].strip() for s in rows if s.startswith(("Rune:", "Soul Core:", "Idol:"))]
        tagged = [(s.lower(), re.sub(r"\{[^{}]*\}", "", s).strip()) for s in rows]
        effects = [v for s, v in tagged if "{rune}" in s]
        enchants = [v for s, v in tagged if ("{enchant}" in s and "{rune}" not in s)
                    or v.startswith("Allocates ")]
        gear.append(item(slot, base, rows[1] if rare and not rows[0].endswith("RARE") else "",
                         [s for s in explicit if not s.startswith("Allocates ")],
                         sockets=len(holes.replace("-", " ").split()) if holes is not None else None,
                         inserts=runes or None, enchants=enchants or None, effects=effects or None))
    return skills, gear, ""


def profile(x):
    if isinstance(x, str):
        return pob(x.strip())
    if x.get("pobCode"):
        skills, gear, _ = pob(x["pobCode"])
        return skills, gear, x.get("sign", "")
    gear, skills = [], set()
    for group in x["skills"]:
        if isinstance(group, dict):
            group = group.get("gems", [group])
        for g in group if isinstance(group, list) else [group]:
            skills.add(g if isinstance(g, str) else g.get("name", g.get("nameSpec", "")))
    for i in x["items"] + x.get("j", []):
        if isinstance(i, list):
            gear.append(item(i[0], i[1], i[2], i[4], enchants=i[3] if len(i)>=8 else ([v for v in (i[3] or []) if v.startswith("Allocates ")] or None),
                             effects=i[5] if len(i) > 5 else None,
                             inserts=i[7] if len(i) > 7 else None))
        else:
            inserts = i.get("socketedItems")
            if isinstance(inserts, list):
                inserts = [v.get("baseType") if isinstance(v, dict) else v for v in inserts]
            sockets = i.get("sockets")
            gear.append(item(i.get("inventoryId", i.get("slot")), i.get("baseType", i.get("base")),
                             i.get("unique", i.get("name", "") if i.get("frameType") == 3 else ""),
                             i.get("explicitMods", i.get("mods", [])),
                             sockets=len(sockets) if isinstance(sockets, list) else i.get("socketCount"),
                             inserts=inserts, enchants=i.get("enchantMods"), effects=i.get("runeMods")))
    return skills, gear, x.get("sign", "")


def records(path):
    with path.open("rb") as f:
        data = f.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise ValueError
    data = data.decode("utf-8-sig").strip()
    x = json.loads(data) if data.startswith(("[", "{")) else data
    return x if isinstance(x, list) else [x]


def layer_flags(encoded):
    layers = json.loads(encoded)
    for kind, values in layers.items():
        if values is None:
            continue
        yield "observed", kind
        for v in ([str(values)] if kind == "socket_count" else values):
            yield kind, v
            if kind == "enchants" and v.startswith("Allocates "):
                yield "anoints", v[10:]
    if any(v is not None for v in layers.values()):
        yield "layouts", encoded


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
        for slot, base, unique, mods, layers in filter(None, gear):
            own[slot].update((base, unique, *mods))
            own[slot].update(layer_flags(layers))
    pairs = Counter()
    seen, ids, counts, slots = set(), set(), Counter(), defaultdict(Counter)
    pending = []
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
                if sign and not isinstance(sign, str):
                    raise ValueError
                pending.append((sign, signature, tuple(sorted(found))))
    # Anonymous duplicates must not shadow signed profiles in either input order.
    for sign, signature, found in sorted(pending, key=lambda x: not x[0]):
        key = ("id", sign) if sign else ("gear", signature, found)
        if key in seen or (not sign and (signature, found) in ids):
            counts["duplicates"] += 1
            continue
        ids.add((signature, found))
        seen.add(key)
        flags = defaultdict(set)
        for slot, base, unique, mods, layers in signature:
            flags[slot].update(layer_flags(layers))
            flags[slot].add(("bases", base))
            if unique:
                flags[slot].add(("uniques", unique))
            for m in mods:
                flags[slot].add(("mods", m))
        def oils(slot):
            return sorted(v for k, v in flags.get(slot, ()) if k == "anoints")
        if oils("Helmet") and oils("Amulet"):
            pairs[tuple(oils("Helmet")), tuple(oils("Amulet"))] += 1
        for slot, values in flags.items():
            slots[slot].update(values)
            slots[slot]["n"] += 1
    if not seen:
        raise ValueError
    def owned(slot, kind, name):
        if not build or slot not in own:
            return None
        if kind in ("bases","uniques","mods"):
            return name in own[slot]
        if (kind,name) in own[slot]:
            return True
        source = "enchants" if kind == "anoints" else kind
        return False if ("observed",source) in own[slot] else None
    out = {}
    for slot, c in sorted(slots.items()):
        n = c.pop("n")
        out[slot] = {"n": n}
        out[slot]["observed"] = {k: c["observed", k] for k in
                                 ("socket_count", "inserts", "enchants", "rune_effects")}
        for kind in ("bases", "uniques", "mods", "socket_count", "inserts", "enchants",
                     "anoints", "rune_effects", "layouts"):
            out[slot][kind] = [
                dict(name=name, count=num, share=round(num / n, 6),
                     owned=owned(slot,kind,name))
                for (key, name), num in sorted(c.items(), key=lambda a: (-a[1], a[0]))
                if key == kind]
    return dict(profiles=len(seen), duplicates=counts["duplicates"], filtered=counts["filtered"],
                helmet_amulet_pairs=[dict(helmet=h, amulet=a, count=count)
                                      for (h,a),count in pairs.most_common()],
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
