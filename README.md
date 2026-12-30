# PoE2 AI 配装提升规划

给自己的 AI 一份角色、一笔预算，问它先买什么，下一步刷什么。支持通用 Agent Skill 和 Python 命令行。

**[下载 ZIP](https://github.com/liuzhanhao-923/poe2-next-upgrade/archive/refs/heads/main.zip)** · [给 AI 的操作说明](SKILL.md) · [报价格式](references/market.md) · [计算方法](references/combat.md)

## 直接把这段发给 AI

> 读取 https://github.com/liuzhanhao-923/poe2-next-upgrade 里的 SKILL.md，在我本机用这套工具分析 PoE2 角色。先确认赛季区服、主要玩法、预算和生存底线。看 poe.ninja 同类玩家都换了什么，用我的角色在 Solved Exile 对照，再按同区同词缀在售中位价，告诉我现在最划算的一件、预算内提升最大的一套、接下来该刷什么。补抗、补属性和损失的天赋点都要扣。只用真实报价和有依据的模拟，缺资料直接列出来。别把我的存档和账号传到公开平台。

AI 需要有本地文件和运行 Python 的权限。支持 Skill 的客户端可将解压后的目录改名为 poe2-next-upgrade，放进该客户端的 skills 目录。也可直接打开项目让 AI 读 SKILL.md。没有 AI 也能在解压后的项目根目录执行下面的命令。

## 两件单换都不涨，为什么一起换能涨？

我们用 [AI Bridge](https://github.com/liuzhanhao-923/poe2-ai-bridge) 把同一个示例角色在 Solved Exile 跑了四遍。冰墙闪电灌注段单换转冰戒、单加冰伤，平均击中都停在 88.3。一起换才到 114.7（+29.9%）。普通段只加冰伤就够了，还能保留原戒指的回蓝和抗性。

[看完整例子、共用成本和比较方法](references/joint.md)。下面三条命令只读随包数据。

~~~sh
python -B scripts/synergy.py examples/wall-cases.json examples/wall-normal.json ring cold
python -B scripts/synergy.py examples/wall-cases.json examples/wall-infused.json ring cold
python -B scripts/frontier.py examples/archer.json
~~~

## 换杖以后，喝药时机也要换吗？

[虚构例子](examples/strategy.json)里，原装低蓝喝药，换装后提前喝药。各自选好操作再独立复测，平均输出从 100 到 110。同一枚戒指给两个技能用，整套费用只算一次。解除耗蓝限制后的 122 仅用来估计还能追回多少输出。

~~~sh
python scripts/strategy.py examples/strategy.json
~~~

[怎样记录每轮、判断差距和核对预算](references/strategy.md)

## 同样五点，换过去值得吗？

[整套比较与资源取舍](references/allocation.md) · [冰法输入](examples/allocation.json) · [弓手输入](examples/archer.json)

> 帮我把原版也放进候选，常驻和两组武器点数分开算。先比较同预算能换的完整方案，再看看多一点能解锁什么。把会丢的防御和手感列出来，收益不值得就直说不用换。

在项目根目录运行下面两条命令。第一条演示为什么普通王多约 5.6% 伤害仍然可以不洗天赋，第二条演示为什么单换弓亏、连戒指一起换却赚。

~~~sh
python -B scripts/allocation.py examples/allocation.json
python -B scripts/allocation.py examples/archer.json
~~~

工具比较你提供的完整配置，不会自动生成所有天赋树。各项底线和可接受跌幅按自己的角色填写。

## 不限流派，先看自己卡在哪里

**[通用方法和四个算例](references/method.md)** · [进阶案例，冰法如何从面板走到战斗模拟](references/how-far.md)

攻击看有效命中，持续伤害看叠层和覆盖，召唤看实际参战时间，触发看同一段时间打了几轮。想刷得更快可比较每小时完成地图数，想少死先看哪种伤害扛不住。

让 AI 先回答三个问题。现在能决定哪件先买？什么条件会让推荐反过来？打一次 BOSS 数什么就能验证？读完再决定要不要搭模拟器。文内附可复制的提问、天赋点标定、打平条件和独立 IceSim 示例。

~~~sh
python scripts/estimate.py examples/decisions.json
~~~

## 先看结果

Python 3.10+。Windows 如果没有 python 命令可改用 py -3。

~~~sh
python scripts/plan.py examples/case.json examples/quotes.csv
~~~

虚构例子，和当前行情无关。玩家有 5 D，原本秒伤 100 万。

| 选择 | 整套变化 | 需要 | 建议 |
|---|---:|---:|---|
| 主技能升一级 | +7% | 1 D | 每花 1 D 收益最高 |
| 单换戒指 | +12% | 不报价 | 最低抗性掉到 61%，先排除 |
| 戒指加补抗鞋 | +12% | 4 D | 预算内提升最大 |
| 长杖 | +26% | 8 D | 如果不买其他东西，还差 3 D |
| 珠宝 | +14% | 两份报价 | 样本不足，先别拿它做预算 |

每小时净赚 1.5 D，留钱买长杖还要刷约两小时。各行都是从同一个起点出发。升完宝石再换戒指是否更好，要把宝石和戒指组合起来重算。独狼用 mode 设为 ssf，不需要交易价格。

## 从自己的角色开始

把个人文件放在仓库外或 private/。下面的输出目录用未存在的新路径。**两个例子分开**，上面是虚构的整套秒伤和报价，下面是冰墙单击的实际操作演示。

1. [筛选同类角色](references/profiles.md)。用 poe.ninja 公开构筑导出或整理好的样本，选核心技能，按部位看高频词缀。自己角色的导出可用英文 PoB2 XML 或纯导入码。示例只有三名虚构角色。
2. [列出候选装备](references/variants.md)。把可买成品或单词缀对照整理成完整英文物品。组内只选一件，组间自动枚举组合，原装也会保留。
3. [对照计算](references/combat.md)。手动读 Solved Exile，或用下面的可选脚本。只要面板读数，没有实战依据时不能把单击当秒伤。
4. [检查价格和底线](references/market.md)。补齐验证状态和同服在售报价，再跑 plan.py 生成 Markdown 和 JSON。先看词缀实际收益，再决定哪些值得去市集搜。

~~~sh
python scripts/profiles.py --build examples/mage.xml --samples examples/peers.json --skill "Frost Wall"
python scripts/variants.py examples/mage.xml examples/options.json --out private/codes
~~~

### 可选的 Solved Exile 批量单击对照

calcs.py 只读法术平均击中（Skill Average Hit）。攻击、持续伤害和其他指标可以用 [AI Bridge](https://github.com/liuzhanhao-923/poe2-ai-bridge) 的 local_compare，再用 [scripts/bridge_report.py 转换结果](references/joint.md#直接读-bridge-的计算结果)。也可以按 examples/case.json 填同场景、同单位、越高越好的正数，再用 plan.py 排序。生存要求单列，别把召唤物单击或持续伤害技能的初始命中当成整套输出。

只有 calcs.py 需要额外安装 Playwright 和桌面 Google Chrome，其他脚本只用 Python 标准库。使用独立虚拟环境更方便。首次加载 [Solved Exile](https://app.solvedexile.com/poe2) 需要联网，脚本在临时、未登录浏览器中只用校验过的虚构角色预热，阻断联网后才导入本地方案。不要替换 examples/mage.xml。第三方网页变化可能使自动读取失效，失败时不会自动改用联网导入。对敏感构筑可跳过这一步，在自己信任的环境计算。

~~~sh
python -m pip install "playwright>=1.48,<2"
python scripts/calcs.py private/codes --skill "Frost Wall" --part "Frost Wall" --out private/hits.json
python scripts/scale.py private/codes/manifest.json private/hits.json --out private/comparison
~~~

脚本只在预热阶段缓存公开的天赋树、目录和计算引擎。导入时按原网址从内存读取，未缓存的请求会被拦截。运行成功后，private/hits.json 应有 base、cold、fast 三行。施法速度不一定改变平均单击，比较每秒伤害还需考虑有效出手次数。

查看 private/comparison/marginal.json 和 draft.json。草稿故意保留未验证状态，逐个核对以后再补齐；直接运行会被拒绝。把填好的配置和报价表另存后运行：

~~~sh
python scripts/plan.py private/case.json private/quotes.csv --out private/result
~~~

## 能力边界

这是分析工具。不会登录、爬取全服、自动买卖、估算未经证实的掉率或替你操作游戏。网页与市集由有权限的 AI 或用户收集，脚本可读取本地样本、成品、报价和计算结果。没有实时数据时，仍能跑离线例子。预设示例没有玩家资料。不要公开自己的导入码、报价原件和计算输出。

更新可使用 git pull 或重新下载 ZIP。测试用 python -B -m unittest discover -s tests 。

## 镶嵌和涂油对照

更新后请从原始样本重新运行 profiles.py，旧汇总缺失的信息无法反推。查看 [单件组合与头盔、项链联动](references/profiles.md) 和 [额外栏位限制](references/variants.md)。例如有两个孔时，应把保留原镶嵌物再加第二件列入候选。
