"""Rank complete, independently evaluated PoE2 loadouts. Standard library only."""
import argparse
import csv
import json
import math
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from statistics import median

def number(x, strictly_positive=False):
    if isinstance(x, bool):
        raise ValueError("需要数字")
    v = float(x)
    if not math.isfinite(v) or v < 0 or (strictly_positive and not v):
        raise ValueError(f"数值无效 {x}")
    return v

def require(condition, message):
    if not condition:
        raise ValueError(message)

def instant(x):
    t = datetime.fromisoformat(x.replace("Z", "+00:00"))
    require(t.tzinfo is not None, "时间请附时区")
    return t

def price_book(config, quotes):
    now = instant(config["as_of"])
    rates = {k:number(v, True) for k,v in config["rates"].items()}
    require(rates.get("D")==1, "rates 以 D 为单位")
    hours = number(config.get("max_hours",24),True)
    book = defaultdict(list)
    seen = set()
    # One observation per seller per exact comparable item, newest first.
    rows = sorted(quotes, key=lambda x:instant(x["time"]), reverse=True)
    for q in rows:
        if any(q[k]!=config[k] for k in ("league","market")):
            continue
        age = (now-instant(q["time"])).total_seconds()/3600
        if not (0 <= age <= hours) or q["unit"] not in rates:
            continue
        key = q["item"], q["seller_key"].strip()
        if not key[1] or key in seen:
            continue
        seen.add(key)
        book[key[0]].append(number(q["price"],True)*rates[q["unit"]])
    return book

def evaluate(config, quotes):
    budget = number(config["budget"])
    speed = number(config.get("div_per_hour",0))
    minimum = number(config.get("min_sellers",5),True)
    require(minimum >= 3 and minimum.is_integer(),"每件至少三位不同卖家")
    mode = config.get("mode","trade")
    require(mode in ("trade","ssf"),"mode 只能为 trade 或 ssf")
    prices = price_book(config,quotes) if mode=="trade" else {}
    floor = config["minimum"]
    require(isinstance(floor,dict) and floor,"填写生存和资源底线")
    def failures(x):
        r = [] if x.get("verified") is True else ["未验证完整搭配"]
        for name,val in floor.items():
            if name not in x["stats"] or float(x["stats"][name]) < number(val) or not math.isfinite(float(x["stats"][name])):
                r.append(name+" 未达标或未知")
        return r
    base = config["base"]
    require(not failures(base), "基准不满足底线，先修复角色或调整比较目标")
    start = number(base["value"],True)
    result = []
    ids = {"base"}
    for c in config["candidates"]:
        ident = c["id"]
        require(ident and ident not in ids, "候选 ID 缺失或重复")
        ids.add(ident)
        value = number(c["value"])
        gain = (value/start-1)*100
        issues = failures(c)
        row = dict(id=ident,name=c["name"],value=value,gain_pct=gain,issues=issues,
                   stats=c["stats"],target=c.get("target",""),quotes={},cost=None)
        result.append(row)
        if issues:
            row["status"]="不可推荐"
            continue
        if gain <= 1e-9:
            row["status"]="目标无提升"
            continue
        if mode=="ssf":
            row["status"]="自刷候选" if row["target"] else "缺获取途径"
            continue
        items = c["items"]
        require(isinstance(items,list), "items 应为数组")
        require(items or c.get("owned") is True or number(c.get("fixed",0))>0,"缺价格项，请显式标记已有 owned")
        fixed = number(c.get("fixed",0))
        cost=low=high=fixed
        for key in items:
            vals=sorted(prices.get(key,[]))
            n=len(vals)
            line=row["quotes"][key]={"n":n}
            if n<minimum:
                issues.append(f"{key} 只有 {n} 份可比报价")
                continue
            a,b,d=vals[(n-1)//4],median(vals),vals[math.ceil(3*(n-1)/4)]
            line.update(q1=a,median=b,q3=d)
            cost+=b
            low+=a
            high+=d
            if d>2*a:
                issues.append(key+" 报价过散，细分词缀")
        if issues:
            row["status"]="待核价"
            continue
        gap=max(0,round(cost-budget,10))
        row.update(cost=cost,low=low,high=high,gap=gap,
                   hours=gap/speed if speed else None,per_pct=cost/gain,
                   status="已有可换" if not cost else "继续攒" if gap else "预算内")
    order=["已有可换","预算内","继续攒","自刷候选","缺获取途径","待核价","目标无提升","不可推荐"]
    result.sort(key=lambda c:(order.index(c["status"]),c.get("per_pct",0),-c["gain_pct"]))
    buyable=[c for c in result if c["status"] in order[:2]]
    best=max(buyable,key=lambda c:c["gain_pct"],default=None)
    return dict(metric=config["metric"],scenario=config["scenario"],base=start,
                budget=budget,mode=mode,as_of=config["as_of"],market=config["market"],
                league=config["league"],value_pick=buyable[0]["id"] if buyable else None,
                max_pick=best["id"] if best else None,rows=result)

def summary(r):
    def label(k):
        return next((c["name"] for c in r["rows"] if c["id"]==k),"暂无")
    lines=[f'# {r["scenario"]} · {r["metric"]} 基准 {r["base"]:g}',
           f'{r["league"]} / {r["market"]} / {r["as_of"]}']
    if r['mode']=="trade":
        lines.append(f'预算 {r["budget"]:g} D，优先看 {label(r["value_pick"])}，预算内提升最高为 {label(r["max_pick"])}')
    else:
        lines.append("独狼仅按目标提升排序，未估算掉率和获取耗时")
    for c in r["rows"]:
        info=[f'\n## {c["name"]} · {c["status"]}',f'{c["gain_pct"]:+.2f}%（{r["base"]:g} 到 {c["value"]:g}）']
        if c["cost"] is not None:
            info.append(f'合计 {c["cost"]:.3g} D（各项四分位数相加 {c["low"]:.3g}–{c["high"]:.3g} D），每提升 1% 约 {c["per_pct"]:.3g} D')
            if c["gap"]:
                info.append(f'还差 {c["gap"]:.3g} D'+(f'，约 {c["hours"]:.2f} 小时' if c["hours"] is not None else ''))
            elif round(c["high"]-r["budget"],10)>0:
                info.append("按偏高报价会超预算，先确认在售")
        if c["target"]:
            info.append(c["target"])
        lines.extend(info+c["issues"])
    return "\n\n".join(lines)+"\n"

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("case",type=Path)
    ap.add_argument("quotes",type=Path,nargs="?")
    ap.add_argument("--out",type=Path)
    args=ap.parse_args()
    config=json.loads(args.case.read_text(encoding="utf-8-sig"))
    rows=[]
    if args.quotes and config.get('mode')!='ssf':
        with args.quotes.open(encoding='utf-8-sig',newline='') as f:
            rows=list(csv.DictReader(f))
    r=evaluate(config,rows)
    print(summary(r))
    if args.out:
        args.out.mkdir(parents=True,exist_ok=False)
        (args.out/"plan.json").write_text(json.dumps(r,ensure_ascii=False,indent=2,allow_nan=False),encoding="utf8")
        (args.out/"plan.md").write_text(summary(r),encoding="utf8")

if __name__=="__main__":
    main()
