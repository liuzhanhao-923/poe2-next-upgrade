"""Choose a rotation per build on pilot runs, then compare on held-out runs."""
import argparse
import json
import math
from pathlib import Path
from statistics import fmean, stdev

import allocation
from allocation import check, numbers
from variants import unique_keys


def analyze(data):
    pilot, test = data["pilot"], data["test"]
    for group in (pilot, test):
        check(isinstance(group, list) and len(group) >= 2 and
              all(type(i) is int for i in group) and len(set(group)) == len(group),
              "每批至少两个不同的整数种子")
    check(set(pilot).isdisjoint(test), "筛选与复测种子不能重合")

    def measure(values, seeds):
        numbers(values, {str(i) for i in seeds}, positive=True)
        return [values[str(i)] for i in seeds]

    rows, samples, builds = {}, {}, []
    for build in [data["current"], *data["alternatives"]]:
        name = build["name"]
        check("scores" not in build, "请用逐轮数据，不能同时填写 scores")
        scenes = build["scenes"]
        check(isinstance(scenes, dict) and scenes and name not in rows, "缺场景或重名")
        rows[name], samples[name], scores = {}, {}, {}
        for scene, runs in scenes.items():
            options = runs["options"]
            check(isinstance(options, dict) and options and
                  all(key.strip() for key in options), "缺少可执行操作")
            trained = {k: fmean(measure(v, pilot)) for k,v in options.items()}
            policy = max(trained, key=trained.get)
            check(runs["selected"] == policy, "复测操作必须与筛选胜者一致，同分取第一项")
            values = samples[name][scene] = measure(runs["held_out"], test)
            score = scores[scene] = fmean(values)
            info = rows[name][scene] = dict(policy=policy, score=score)
            if "unlimited" in runs:
                ref = fmean(measure(runs["unlimited"], test))
                info.update(unlimited=ref, headroom_pct=100*(ref/score-1))
        builds.append(dict(build, scores=scores))

    plan = allocation.analyze(dict(data, current=builds[0], alternatives=builds[1:]))
    for name, scenes in rows.items():
        for scene, row in scenes.items():
            base = samples[builds[0]["name"]][scene]
            diff = [v-b for v,b in zip(samples[name][scene], base)]
            row.update(delta=fmean(diff), paired_se=stdev(diff)/math.sqrt(len(test)),
                       gain_pct=plan["rows"][name]["gain_pct"][scene])
    return dict(comparison=rows, plan=plan)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("file", type=Path)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    try:
        result = analyze(json.loads(args.file.read_text(encoding="utf-8-sig"),
                                    object_pairs_hook=unique_keys))
        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
        else:
            for name, scenes in result["comparison"].items():
                for scene, row in scenes.items():
                    print(name, scene, row["policy"], f"复测 {row['score']:.2f}",
                          f"相对原装 {row['gain_pct']:+.2f}%",
                          f"配对差值 {row['delta']:+.2f}，标准误 {row['paired_se']:.2f}")
                    if "unlimited" in row:
                        print(f"  解除资源限制 {row['unlimited']:.2f}，变化 {row['headroom_pct']:+.2f}%")
            allocation.report(result["plan"])
    except (ValueError, KeyError, AttributeError, TypeError, OverflowError, OSError) as exc:
        ap.error(str(exc))
