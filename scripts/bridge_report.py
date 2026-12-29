"""Convert ordered AI Bridge results to one checked observation per case."""
import argparse
import json
from pathlib import Path
from plan import number, require
from variants import unique_keys

METRICS = ("Skill Average Hit", "Average Damage", "MH Average Hit", "OH Average Hit",
           "Skill DoT DPS", "Skill DPS", "Effective Hit Pool")

def convert(manifest, result, order, skill, part, metric):
    require(metric in METRICS and skill and part, "请指定同一个技能、阶段和指标")
    ids = [x["id"] for x in manifest["cases"]]
    builds = result["builds"]
    require(len(order) == len(ids) == len(set(ids)) == len(builds)
            and set(order) == set(ids) and "base" in ids, "请按实际调用顺序列出每个方案 ID 一次")
    rows = []
    for key, build in zip(order, builds):
        require(build["skill"] == skill and part in build["parts"], key+" 技能或阶段不匹配")
        data = build["parts"][part]
        summary = data.get("summary",data)
        require(metric in summary, key+" 缺少 "+metric)
        raw = summary[metric]
        value = number(raw.replace(",","") if isinstance(raw,str) else raw, True)
        rows.append(dict(id=key, value=value, verified=False, stats={},
                         warnings=build.get("warnings",[]), panel=summary))
    return dict(metric=metric,skill=skill,part=part,rows=rows)

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest",type=Path)
    p.add_argument("result",type=Path)
    p.add_argument("--order",nargs="+",required=True)
    p.add_argument("--skill",required=True)
    p.add_argument("--part",required=True)
    p.add_argument("--metric",choices=METRICS,required=True)
    p.add_argument("--out",type=Path,required=True)
    a = p.parse_args()
    try:
        inputs = [json.loads(x.read_text(encoding="utf-8-sig"),object_pairs_hook=unique_keys)
                  for x in (a.manifest,a.result)]
        payload = convert(*inputs,a.order,a.skill,a.part,a.metric)
        text = json.dumps(payload,ensure_ascii=False,allow_nan=False,indent=2)
        with a.out.open("x",encoding="utf8") as f:
            f.write(text)
    except (OSError,TypeError,KeyError,AttributeError,ValueError) as e:
        p.error(str(e))
