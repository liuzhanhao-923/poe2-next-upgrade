"""Compare complete variants to baseline and to their one-option neighbours."""
from pathlib import Path
import json
import argparse
from statistics import median
from plan import number,require

def compare(manifest,report):
    observed={r["id"]:number(r["value"],True) for r in report["rows"]}
    index={tuple(r["options"]):r for r in manifest["cases"]}
    require(len(index)==len(manifest["cases"])==len(observed)==len(report["rows"]) and
            {r["id"] for r in index.values()}==set(observed) and index[()]["id"]=="base",
            "清单和数值不匹配")
    base=observed["base"]
    edges={}
    variants=[]
    for ids,row in index.items():
        if not ids:
            continue
        n=observed[row["id"]]
        for opt in ids:
            prior=index[tuple(i for i in ids if i!=opt)]["id"]
            edges.setdefault(opt,[]).append((n/observed[prior]-1)*100)
        variants.append(dict(id=row["id"],name=row["id"],value=n,items=list(ids),
                             target="",verified=False,stats={}))
    effects={}
    for opt,x in edges.items():
        effects[opt]=dict(slots=index[(opt,)]["slots"],n=len(x),minimum=min(x),
                          median=median(x),maximum=max(x),alone=(observed[opt]/base-1)*100)
    return effects,dict(league="",market="",as_of="",metric=report["metric"],
                        scenario=" / ".join(s for s in [report.get("skill"),report.get("part")] if s),
                        rates={"D":1},minimum={},budget=0,base=dict(value=base,verified=False,stats={}),
                        candidates=variants)

if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("manifest",type=Path)
    cli.add_argument("results",type=Path)
    cli.add_argument("--out",type=Path,required=True)
    a=cli.parse_args()
    effects,draft=compare(*(json.loads(f.read_text(encoding="utf-8-sig")) for f in (a.manifest,a.results)))
    a.out.mkdir(exist_ok=False,parents=True)
    for key,record in [("marginal",effects),("draft",draft)]:
        (a.out/(key+".json")).write_text(json.dumps(record,indent=2,ensure_ascii=False),encoding="utf8")
    for opt,r in effects.items():
        print(opt,"单换 %+.2f%%，%d 组配对中位数 %+.2f%%，范围 %+.2f%% ~ %+.2f%%"%
              (r["alone"],r["n"],r["median"],r["minimum"],r["maximum"]))
