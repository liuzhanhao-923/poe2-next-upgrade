"""在同一批合法整套方案里找出仍值得取舍的选择。"""
import argparse
import json
from pathlib import Path

import allocation


def dominates(a, b):
    """Require a strict improvement somewhere. Equal builds remain alternatives."""
    better = False
    for field in ("scores", "defense", "use"):
        for key, x in a[field].items():
            y = b[field][key]
            if field == "use":
                x, y = y, x
            if x < y:
                return False
            if x > y:
                better = True
    return better


def analyze(data):
    result = allocation.analyze(data)
    # Use the same hard limits as allocation. min_gain_pct only affects choice.
    allowed = {k: row for k, row in result["rows"].items() if not row["issues"]}
    beaten = {
        name: [other for other, rival in allowed.items()
               if other != name and dominates(rival, row)]
        for name, row in allowed.items()
    }
    result.update(min_gain_pct=data["min_gain_pct"],
                  frontier=[k for k, winners in beaten.items() if not winners],
                  dominated_by={k: winners for k, winners in beaten.items() if winners})
    return result


def report(result):
    print("当前", result["current"], "｜主场景", result["target"],
          "｜最高", result["best"] or "无", "｜原规则建议", result["choice"] or "无")
    print(f"换装门槛 {result['min_gain_pct']:g}% 只影响原规则建议，不筛掉仍有取舍的方案。")
    print("可选", "、".join(result["frontier"]) or "无合格方案")
    for name, row in result["rows"].items():
        if row["issues"]:
            print(name, "未通过", "、".join(row["issues"]))
        elif name in result["dominated_by"]:
            print(name, "在所有指标上都不占优，以下方案至少有一项更好",
                  "、".join(result["dominated_by"][name]))
        else:
            print(name, "相对原装", "、".join(f"{k} {v:+.2f}%" for k, v in row["gain_pct"].items()))
            for label, field in (("防御", "defense"), ("占用", "use")):
                print(" ", label, "、".join(f"{k} {v:g}" for k, v in row[field].items()))
    print("仅比较输入中的指标，未记录的手感、操作和防御差异需要另查。")


if __name__ == "__main__":
    from variants import unique_keys
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        result = analyze(json.loads(args.file.read_text(encoding="utf-8-sig"),object_pairs_hook=unique_keys))
        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
        else:
            report(result)
    except (ValueError, TypeError, KeyError, OSError, OverflowError, AttributeError) as error:
        parser.error(str(error))
