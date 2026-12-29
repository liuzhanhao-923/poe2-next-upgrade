"""用四份或八份同条件结果拆分单项、两项与三项共同作用。"""
import argparse
from itertools import combinations
import json
from math import fsum, isfinite, log, expm1
from pathlib import Path

from plan import number, require
from variants import unique_keys


def names(values):
    require(isinstance(values, (tuple, list)) and all(
        isinstance(x, str) and x.strip() == x and x and x.lower() != "base"
        for x in values), "候选应为非空名称列表，不能包含 base")
    require(len({x.casefold() for x in values}) == len(values), "候选重复")
    return frozenset(values)


def rows(data, key):
    require(isinstance(data, dict) and isinstance(data.get(key), list), "缺少 " + key)
    seen = set()
    for row in data[key]:
        cid = row.get("id") if isinstance(row, dict) else None
        require(isinstance(cid, str) and cid.strip() == cid and cid, "方案 ID 无效")
        require(cid.casefold() not in seen, "重复方案 ID " + cid)
        seen.add(cid.casefold())
        yield cid, row


def analyze(manifest, report, options):
    full = names(options)
    require(2 <= len(full) <= 3, "请选择两个或三个不同的候选 ID")
    cases = {}
    for cid, row in rows(manifest, "cases"):
        group = names(row.get("options"))
        require(group not in cases, "同一组合出现多次")
        require((cid == "base") == (not group), "原档须为 base 且 options 为空")
        cases[group] = cid
    values = {}
    for cid, row in rows(report, "rows"):
        try:
            values[cid] = number(row.get("value"), True)
        except (ValueError, TypeError, OverflowError):
            raise ValueError(cid + " 需要有限正数") from None
    require(set(cases.values()) == set(values), "清单和结果的方案 ID 不一致")
    require(isinstance(report.get("metric"), str) and report["metric"].strip(), "缺少指标 metric")
    require(frozenset() in cases, "缺少原档 base")
    base = values["base"]
    dividends = {}
    log_terms = {}
    terms = []
    for size in range(1, len(options) + 1):
        for subset in combinations(options, size):
            key = frozenset(subset)
            require(key in cases, "缺少对照 " + "+".join(subset) + "，请补齐同条件结果或合并绑定项")
            gain = (values[cases[key]] / base - 1) * 100
            require(isfinite(gain), "数值超出计算范围")
            # Each smaller subset already owns its standalone or joint change.
            dividends[key] = gain - fsum(v for s, v in dividends.items() if s < key)
            log_terms[key] = (log(values[cases[key]]) - log(base)
                              - fsum(v for s, v in log_terms.items() if s < key))
            terms.append(dict(options=list(subset), interaction_pp=dividends[key],
                              extra_vs_product_pct=100*expm1(log_terms[key])))
    final = values[cases[full]]
    by_option = {}
    for opt in options:
        prev = values[cases[full - {opt}]]
        last = (final / prev - 1) * 100
        require(isfinite(last), "数值超出计算范围")
        by_option[opt] = dict(
            alone_pct=dividends[frozenset([opt])],
            shapley_pp=fsum(v / len(s) for s, v in dividends.items() if opt in s),
            last_pct=last)
    return dict(metric=report["metric"], skill=report.get("skill"), part=report.get("part"),
                base=base, final=final, gain_pct=(final / base - 1) * 100,
                terms=terms, by_option=by_option)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("manifest", type=Path)
    cli.add_argument("results", type=Path)
    cli.add_argument("options", nargs="+", help="候选 ID，如 A B 或 A B C")
    cli.add_argument("--json", action="store_true")
    a = cli.parse_args()
    try:
        data = [json.loads(p.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_keys)
                for p in (a.manifest, a.results)]
        r = analyze(*data, a.options)
        if a.json:
            print(json.dumps(r, ensure_ascii=False, allow_nan=False, indent=2))
            return
    except (OSError, ValueError, OverflowError, RecursionError) as exc:
        cli.error(str(exc))
    print(" / ".join(str(r[k]) for k in ("metric", "skill", "part") if r[k]))
    print("原档 {base}，全部换完 {final}，合计 {gain_pct:+.2f}%".format(**r))
    for term in r["terms"]:
        if len(term["options"]) > 1:
            print("+".join(term["options"]), "相对加法 %+.2f 个百分点，扣除低阶乘积后 %+.2f%%" %
                  (term["interaction_pp"], term["extra_vs_product_pct"]))
    for name, entry in r["by_option"].items():
        print(name, "单换 {alone_pct:+.2f}%，平均分摊后贡献 {shapley_pp:+.2f} 个百分点，"
              "已有其余项时再换 {last_pct:+.2f}%".format(**entry))
    print("贡献按所有顺序平均。各项最后换的收益不能相加。请另核对可用性、预算和生存。")


if __name__ == "__main__":
    main()
