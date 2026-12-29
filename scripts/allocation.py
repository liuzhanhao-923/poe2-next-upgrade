"""Compare measured complete builds under explicit resource and survival limits."""
import argparse
import json
import math
from pathlib import Path


def check(ok, why):
    if not ok:
        raise ValueError(why)


def numbers(values, keys=None, positive=False):
    check(isinstance(values, dict) and (keys is None or values.keys() == keys),
          "字段缺失或不一致，请显式填入每项资源、场景和防御")
    for k, v in values.items():
        check(k and type(v) in (int, float) and math.isfinite(v)
              and (v > 0 if positive else v >= 0), f"无效数值 {k}")
    return values


def check_resources(item, use):
    """One line per physical cost. Multiple modules may reference it."""
    if "payments" not in item:
        return {}
    entries = item["payments"]
    check(isinstance(entries, list), "payments 应为列表")
    seen, shared = set(), {}
    totals = {k: [] for k in use}
    for entry in entries:
        check(isinstance(entry, dict), "资源明细格式不正确")
        key, owners = entry["id"], entry["modules"]
        check(isinstance(key, str) and key.strip() and key not in seen, "资源 ID 为空或重复")
        seen.add(key)
        check(isinstance(owners,list) and owners and all(isinstance(m,str) and m.strip() for m in owners)
              and len(set(owners)) == len(owners), "受益模块不能为空或重复")
        costs = numbers(entry["use"])
        check(costs and costs.keys() <= use.keys(), "资源明细未列入预算")
        for k, v in costs.items():
            totals[k].append(v)
        if len(owners)>1:
            shared[key] = owners
    for k, values in totals.items():
        check(math.isclose(math.fsum(values),use[k],rel_tol=1e-12,abs_tol=1e-12),
              f"{item['name']} 的 {k} 明细合计与 use 不一致")
    return shared


def analyze(data):
    caps = numbers(data["limits"])
    steps = numbers(data.get("relax", {}), positive=True)
    check(caps and steps.keys() <= caps.keys(), "资源名不匹配")
    base = data["current"]
    defense = numbers(base["defense"])
    scores = numbers(base["scores"], positive=True)
    floors = numbers(data["minimum"])
    check(defense and scores and floors and floors.keys() <= defense.keys(), "缺少对照指标")
    guard = data["protect"]
    check(isinstance(guard, list) and set(guard) <= defense.keys(), "保护项不在防御表中")
    target = data["target"]
    check(target in scores, "未知主场景")
    threshold = numbers({"min_gain": data["min_gain_pct"]})["min_gain"]
    worst = numbers({"max_loss": data["max_loss_pct"]})["max_loss"]
    rows = {}
    for item in [base] + data["alternatives"]:
        name = item["name"]
        check(isinstance(name, str) and name.strip() and name not in rows, "方案名称空或重复")
        use = numbers(item["use"], caps.keys())
        shared = check_resources(item, use)
        hp = numbers(item["defense"], defense.keys())
        acts = numbers(item["scores"], scores.keys(), True)
        gain = {k: 100 * (acts[k] / v - 1) for k, v in scores.items()}
        losses = {k: hp[k]-v for k, v in defense.items() if hp[k] < v}
        issues = [] if item.get("verified") is True else ["配装或数据未核实"]
        issues += [k+"未达底线" for k, v in floors.items() if hp[k] < v]
        issues += [k+"为保留项" for k in losses if k in guard]
        issues += [k+"跌幅过大" for k, v in gain.items() if v < -worst-1e-9]
        rows[name] = dict(use=use, scores=acts, defense=hp, gain_pct=gain,
                          losses=losses, issues=issues, shared=shared)

    def excess(row, budget):
        return [k+"超限" for k, v in budget.items() if row["use"][k] > v]

    def best(budget):
        allowed = [k for k, v in rows.items() if not v["issues"] and not excess(v, budget)]
        return max(allowed, key=lambda k: rows[k]["scores"][target], default=None)

    original = base["name"]
    top = best(caps)
    choice = top
    valid = not rows[original]["issues"] and not excess(rows[original], caps)
    if valid and rows[top]["gain_pct"][target] + 1e-9 < threshold:
        choice = original
    relax = {}
    if top:
        for k, step in steps.items():
            new = best({**caps, k: caps[k]+step})
            delta = rows[new]["scores"][target] / rows[top]["scores"][target] - 1
            relax[k] = dict(step=step, best=new, gain_pct=100*delta)

    interactions = []
    verified = {x["name"] for x in [base]+data["alternatives"] if x.get("verified") is True}
    for left, right, joint in data.get("pairs", []):
        check(len({original, left, right, joint}) == 4 and
              {original, left, right, joint} <= verified, "缺少独立的 A/B/AB 对照")
        def ratio(key):
            return rows[key]["scores"][target] / scores[target]
        interactions.append(dict(A=left, B=right, AB=joint,
                                 net=rows[joint]["scores"][target] - rows[left]["scores"][target]\
                                 - rows[right]["scores"][target] + scores[target],
                                 extra_pct=100*(ratio(joint)/(ratio(left)*ratio(right))-1)))
    for row in rows.values():
        row["issues"].extend(excess(row, caps))
    return dict(current=original, best=top, choice=choice, target=target,
                rows=rows, relax=relax, interactions=interactions)


def report(result):
    target = result["target"]
    pick = result["choice"]
    print("建议", "无合格方案" if pick is None else
          ("保留现状" if pick == result["current"] else pick))
    print("主场景", target, "｜约束内最高", result["best"] or "无")
    for name, row in result["rows"].items():
        for key, owners in row["shared"].items():
            print(name, key, "由", "、".join(owners), "共用，成本只计一次")
        print(name, " ".join(f"{k} {v:+.2f}%" for k, v in row["gain_pct"].items()))
        if row["losses"]:
            print("  损失", "、".join(f"{k} {v:+g}" for k, v in row["losses"].items()))
        if row["issues"]:
            print("  不入选", "、".join(row["issues"]))
    for k, v in result["relax"].items():
        print(f"候选内放宽 {k} {v['step']:g}，最优为 {v['best']}，{target} {v['gain_pct']:+.2f}%")
    for x in result["interactions"]:
        print(f"{x['AB']} 联动净增量 {x['net']:+g}，相对独立相乘 {x['extra_pct']:+.2f}%")
    print("只比较已提供的整套数据。放宽后无提升也可能是缺少候选。")


if __name__ == "__main__":
    from variants import unique_keys
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        result = analyze(json.loads(args.file.read_text(encoding="utf-8-sig"),object_pairs_hook=unique_keys))
    except (ValueError, TypeError, KeyError, OSError, OverflowError) as error:
        parser.error(str(error))
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
    else:
        report(result)
