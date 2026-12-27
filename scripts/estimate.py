"""Sensitivity check before spending time on a combat model. No network."""
import argparse
import json
import math
import statistics
from pathlib import Path


def positive(x):
    if type(x) not in (int, float) or not math.isfinite(x) or x <= 0:
        raise ValueError("伤害和倍率须为正数")
    return x


def fraction(x):
    if type(x) not in (int, float) or not 0 <= x <= 1:
        raise ValueError("占比必须在 0 到 1 之间")
    return x


def calibrate(routes):
    rates = []
    for route in routes:
        points = route["points"]
        if type(points) is not int or points < 1:
            raise ValueError("天赋投入必须为正整数，包含过路点")
        rates.append((positive(route["after"]) / positive(route["before"])) ** (1/points) - 1)
    if not rates:
        return None
    return {"n": len(rates), "min": min(rates), "median": statistics.median(rates), "max": max(rates)}


def estimate(case, ref=None):
    level=case["mode"]
    if level not in ("panel","weighted","cycle"):
        raise ValueError("mode 只能是 panel、weighted 或 cycle")
    if level=="cycle":
        if not str(case.get("reason","")).strip():
            raise ValueError("说明次数或循环会变的原因")
        return dict(name=case["name"], next="需补战斗数据", reason=case["reason"])
    if case.get("fixed_counts") is not True:
        raise ValueError("尚未确认次数固定，改用 cycle")
    changes=case["changes"]
    if not changes or len({c["source"] for c in changes})!=len(changes):
        raise ValueError("至少一项，每个伤害来源只能写一次")
    if sum(fraction(c["share"]) for c in changes)>1+1e-10:
        raise ValueError("旧配置伤害占比总和超过 100%")
    if level=="panel" and (len(changes)!=1 or changes[0]["share"]!=1):
        raise ValueError("单段面板比较只针对本段，share 必须为 1")
    bounds=[0.,0.]
    for c in changes:
        low,high=map(fraction,c["coverage"])
        if high<low or (level=="panel" and low!=1):
            raise ValueError("覆盖区间无效")
        active=positive(c["ratio"])
        inactive=positive(c["otherwise"])
        delta=sorted(c["share"]*(inactive-1+u*(active-inactive)) for u in (low,high))
        bounds=[x+y for x,y in zip(bounds,delta)]
    threshold=case.get("target_pct",0)
    if type(threshold) not in (float,int) or not math.isfinite(threshold):
        raise ValueError("比较门槛用百分数")
    values=[round(100*b,8) for b in bounds]
    decision=("区间都超过目标" if values[0]>threshold else
              "区间都不超过目标" if values[1]<=threshold else "先核对覆盖率，结论会变")
    out=dict(name=case["name"],scope="该段面板" if level=="panel" else "整套估算",
             gain_pct=values,target_pct=threshold,next=decision)
    if len(changes)==1 and level=="weighted" and active!=inactive and c["share"]>0:
        pivot=(threshold/100/c["share"]+1-inactive)/(active-inactive)
        if 0<pivot<1:
            out["break_even_coverage"]=pivot
    if level=="weighted" and ref and ref["median"]>0 and ref["n"]>=3:
        out["equivalent_points"]=[round(math.log1p(b)/math.log1p(ref["median"]),2) for b in bounds]
    return out


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("file",type=Path)
    args=p.parse_args()
    doc=json.loads(args.file.read_text(encoding="utf-8-sig"))
    ref=calibrate(doc.get("routes",[]))
    if ref:
        print(f"本角色标尺，{ref['n']} 组路线，每点中位 {ref['median']:.2%}，范围 {ref['min']:.2%} 至 {ref['max']:.2%}")
    for case in doc["cases"]:
        r=estimate(case,ref)
        print("\n"+r["name"])
        if "reason" in r:
            print(r["next"],r["reason"])
            continue
        lo,hi=r["gain_pct"]
        print(r["scope"], f"{lo:+.2f}%" if lo==hi else f"{lo:+.2f}% 至 {hi:+.2f}%",
              f"与 {r['target_pct']:g}% 比较，{r['next']}")
        if "break_even_coverage" in r:
            print(f"打平目标需要的覆盖率 {r['break_even_coverage']:.1%}")
        if "equivalent_points" in r:
            a,b=r["equivalent_points"]
            print("约合普通输出天赋点",a if a==b else f"{a} 至 {b}")


if __name__=="__main__":
    main()
