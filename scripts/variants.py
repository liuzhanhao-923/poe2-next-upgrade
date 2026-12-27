"""Build bounded offline PoB2 equipment cases. Uses no network and no simulator."""
import argparse
import base64
import binascii
from copy import deepcopy
import itertools
import json
import math
from pathlib import Path
import re
import zlib
import xml.etree.ElementTree as ET


SLOTS = {"Ring 1", "Ring 2", "Amulet", "Helmet", "Body Armour",
         "Gloves", "Boots", "Belt", "Weapon 1", "Weapon 2",
         "Weapon 1 Swap", "Weapon 2 Swap"}
SIZE = 8 * 1024 * 1024
RESERVED = re.compile(r"(?:base|manifest|con|prn|aux|nul|com[0-9]|lpt[0-9])$", re.I)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def load_player(path):
    with Path(path).open("rb") as file:
        buf = file.read(SIZE + 1)
    require(len(buf) <= SIZE, "角色文件超过 8 MiB")
    buf = buf.decode("utf-8-sig").strip()
    if not buf.startswith("<"):
        raw = "".join(buf.split()).encode("ascii")
        packed = base64.b64decode(raw + b"=" * (-len(raw) % 4), altchars=b"-_", validate=True)
        decoder = zlib.decompressobj()
        raw = decoder.decompress(packed, SIZE + 1)
        require(decoder.eof and len(raw) <= SIZE and not decoder.unused_data, "导入码过长、损坏或截断")
        buf = raw.decode("utf-8-sig")
    require("<!DOCTYPE" not in buf.upper() and "<!ENTITY" not in buf.upper(), "不支持 DTD")
    tree = ET.fromstring(buf)
    require(tree.tag == "PathOfBuilding2" and tree.find("Build") is not None,
            "需要 PathOfBuilding2 导出文件")
    return tree


def active(parent, tag, key):
    choices = parent.findall(tag)
    require(choices, "缺少 " + tag)
    selected = parent.get(key, "1")
    keep = [c for idx, c in enumerate(choices, 1) if c.get("id", str(idx)) == selected]
    require(len(keep) == 1, "无法确定当前 " + tag)
    for c in choices:
        if c is not keep[0]:
            parent.remove(c)
    parent.set(key, keep[0].get("id", "1"))
    return keep[0]


def clean(root):
    """Only the current loadout. Local output is still private."""
    root.attrib.clear()
    for node in list(root):
        if node.tag not in {"Build", "Tree", "Items", "Skills", "Config", "Calcs"}:
            root.remove(node)
    build = root.find("Build")
    for n in list(build):
        if n.tag not in {"TimelessData"}:
            build.remove(n)
    if root.find("Calcs") is not None:
        root.find("Calcs").clear()
    for section, tag, key in [("Skills","SkillSet","activeSkillSet"),
                              ("Tree","Spec","activeSpec"), ("Config","ConfigSet","activeConfigSet")]:
        parent = root.find(section)
        if parent is not None and parent.findall(tag):
            active(parent, tag, key)
    for el in root.iter():
        for key in list(el.attrib):
            if key.lower() in {"accountname", "account", "charactername", "character", "realm",
                               "league", "title", "label", "notes", "note", "uuid", "profile", "author"}:
                del el.attrib[key]
        for child in list(el):
            if child.tag in {"Notes", "Note", "URL", "PlayerStat", "MinionStat", "FullDPSSkill"}:
                el.remove(child)
    items = root.find("Items")
    require(items is not None, "缺少 Items")
    equipment = active(items, "ItemSet", "activeItemSet")
    used = {n.get("itemId") for n in root.iter() if n.tag in {"Socket", "Slot"}}
    for item in list(items):
        if item is equipment:
            continue
        if item.tag != "Item" or item.get("id") not in used:
            items.remove(item)
            continue
        item.text = strip_ids(item.text or "")
    return root


def strip_ids(text):
    return "\n" + "\n".join(l.strip() for l in text.strip().splitlines()
                              if not re.match(r"^(?:Unique ID|Item ID|Account|Owner|Note|Seller):",
                                              l.strip(), re.I)) + "\n"


def validate_item(text):
    require(isinstance(text, str) and 0 < len(text) < 32768, "物品文本无效")
    text = strip_ids(text)
    lines = text.strip().splitlines()
    require(len(lines) >= 2 and re.fullmatch(r"Rarity: (NORMAL|MAGIC|RARE|UNIQUE)", lines[0])
            and not re.search(r"^Rarity:", "\n".join(lines[1:]), re.M)
            and not any(l.startswith("----") for l in lines), "需要单件完整英文 PoB 物品文本")
    rare = lines[0] == "Rarity: RARE"
    require(len(lines) >= (3 if rare or lines[0].endswith("UNIQUE") else 2), "缺少物品基底")
    require(not re.search(r"https?://|[\x00-\x08\x0b-\x1f]", text, re.I), "物品含网址或控制字符")
    require(sum("{desecrated}" in l.lower() for l in lines if not l.startswith(("Prefix:", "Suffix:"))) <= 1,
            "疑似两条亵渎，复合词缀请改用手工复核")
    for side in ("prefix", "suffix"):
        count = max(sum(l.lower().startswith(side+":") and l.strip().lower() != side+":" for l in lines),
                    sum("{"+side+"}" in l.lower() for l in lines))
        require(count <= 3, "疑似超过三条 " + side)
    return text


def enumerate_cases(config, limit):
    require(isinstance(config, dict) and set(config) == {"groups"}, "顶层只接受 groups")
    groups = config["groups"]
    require(isinstance(groups, list) and 1 <= len(groups) <= len(SLOTS), "需要 1 至 12 个候选组")
    require(all(isinstance(g, list) and g for g in groups), "组不能为空")
    count = math.prod(len(g)+1 for g in groups)-1
    require(1 <= limit <= 256 and count <= limit, f"预计生成 {count} 个变体，请缩小范围或调整 --limit (1–256)")
    ids, seen = set(), set()
    for group in groups:
        current = set()
        for case in group:
            require(isinstance(case, dict) and set(case) == {"id", "slots"}, "每项只接受 id 和 slots")
            cid, slots = case["id"], case["slots"]
            require(isinstance(cid,str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,19}", cid)
                    and not RESERVED.fullmatch(cid) and cid.lower() not in ids, "候选 ID 重复、保留或格式不合法")
            ids.add(cid.lower())
            require(isinstance(slots,dict) and slots and set(slots) <= SLOTS, "未知或空装备位")
            require(not seen.intersection(slots), "不同组不能替换同一装备位")
            current.update(slots)
        seen.update(current)
    yield "base", [], {}
    for selected in itertools.product(*[[None]+g for g in groups]):
        choices = [c for c in selected if c]
        if choices:
            names = [c["id"] for c in choices]
            yield "+".join(names), names, {k:v for c in choices for k,v in c["slots"].items()}


def external_slots(text):
    """These grants change Tree/Sockets or Skills, which item swaps cannot rebuild."""
    grants = []
    for raw in text.splitlines():
        line = re.sub(r"\{[^{}]*\}", "", raw).replace("’", "'").casefold()
        line = " ".join(line.split())
        if re.search(r"\ballocates (?:zarokh'?s gift|augmented flesh)\b"
                     r"|\b(?:additional skill slots?|(?:sinister|additional) jewel sockets?)\b", line):
            grants.append(line)
    return sorted(grants)


def replace(root, changes):
    items = root.find("Items")
    for name, text in changes.items():
        text = validate_item(text)
        slots = [s for s in items.findall("ItemSet/Slot") if s.get("name") == name]
        require(len(slots)==1, "角色不含该装备位 " + name)
        iid = slots[0].get("itemId")
        matches = [i for i in items.findall("Item") if i.get("id") == iid]
        require(iid and iid != "0" and len(matches)==1, "仅替换已装备的物品 " + name)
        require(sum(el.get("itemId")==iid for el in root.iter() if el.tag in {"Slot","Socket"})==1,
                "物品由多处共用，先在 PoB 分开")
        item = matches[0]
        require(external_slots(text) == external_slots(item.text or ""),
                name + " 的额外珠宝孔或技能栏发生变化。请在模拟器中重新分配珠宝和技能，导出完整变体后独立对照。")
        def grants(t):
            return sorted(l for l in t.splitlines() if re.search(r"grants skill|grants level|\{skill:",l,re.I))
        require(grants(text)==grants(item.text), name+" 自带技能变化，必须手工重连后独立对照")
        for skill in root.iter("Skill"):
            prefix = "Item:"+iid+":"
            if skill.get("source","").startswith(prefix):
                lines = text.strip().splitlines()
                require(grants(text) and lines[0] in ("Rarity: RARE","Rarity: UNIQUE"), "无法安全更新物品技能")
                skill.set("source", prefix+lines[1]+", "+lines[2] if lines[0].endswith("RARE") else prefix+lines[1])
        item.text = text
    return root


def unique_keys(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "JSON 有重复键")
    return result


def generate(player, options, out, limit=64):
    base = clean(load_player(player))
    require(Path(options).stat().st_size <= SIZE, "候选清单过大")
    config = json.loads(Path(options).read_text(encoding="utf-8-sig"), object_pairs_hook=unique_keys)
    out = Path(out)
    require(not out.exists(), "请换一个尚不存在的输出目录")
    rows, payloads = [], []
    total = 0
    for cid, names, changes in enumerate_cases(config, limit):
        try:
            root = replace(deepcopy(base), changes)
        except ValueError as exc:
            raise ValueError(cid + ": " + str(exc)) from exc
        xml = ET.tostring(root, encoding="utf-8")
        total += len(xml)
        require(total <= 128*1024*1024 and len(xml) <= SIZE, "批次过大，请减少变体")
        payloads.append(base64.urlsafe_b64encode(zlib.compress(xml, 9)))
        rows.append({"id":cid, "options":names, "slots":sorted(changes), "file":cid+".txt"})
    out.mkdir(parents=True, mode=0o700)
    for row, code in zip(rows, payloads):
        (out / row["file"]).write_bytes(code)
    (out / "manifest.json").write_text(json.dumps({"cases":rows},indent=2), encoding="utf-8")
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("player")
    p.add_argument("options")
    p.add_argument("--out", required=True)
    p.add_argument("--limit", type=int, default=64)
    a = p.parse_args()
    try:
        rows = generate(a.player,a.options,a.out,a.limit)
    except (ValueError,ET.ParseError,zlib.error, binascii.Error,OSError,RecursionError) as exc:
        p.exit(2, "生成失败：" + (str(exc) if type(exc) is ValueError else type(exc).__name__) + "\n")
    print("已生成基准及", len(rows)-1, "个本地候选。请在 Solved Exile 验证可用性和数值。")


if __name__ == "__main__":
    main()
