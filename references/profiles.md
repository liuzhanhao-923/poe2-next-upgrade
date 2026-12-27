# 从同流派角色找换装方向

先在 poe.ninja 选同游戏版本、赛季、交易环境、升华和技能，也要区分低血、能量护盾、魔力承伤等路线。挑几档等级，记录筛选口径和日期。只用获准读取的公开构筑导出，把每份 PoB 代码保存成一个纯文本文件，放进本地 private/peers 目录。自己的 PoB XML 或压缩码单独存成 private/me.xml 或 private/me.txt。不要把账号、Cookie 或个人存档放进分享包。

在 Skill 根目录运行以下命令，输出文件必须尚不存在。

    python scripts/profiles.py --build private/me.xml --samples private/peers --skill "Ice Nova" --skill "Comet" --out private/directions.json

也可用 python scripts/profiles.py --samples private/ladder.json --skill "Ice Nova" 只看样本统计。多个 --skill 取交集，按英文技能全名忽略大小写，检查角色是否携带，不判断是不是主技能或同一组连法。升华、等级、版本和装备体系在收集时筛选。目录只读第一层的 .txt、.xml、.pob、.json，每文件最多 16 MiB。直接给网址、截图或天梯网页不能解析。

## 可选的 JSON 输入

每份文件可以是一条角色记录或多条记录组成的数组。可以传 pobCode 字段，或按下面的精简格式整理。缺字段的样本会中止分析，只有明确写明 error 且没有装备列表的行可跳过。

    [
      {"skills":[["Ice Nova","Freeze"],["Cast on Elemental Ailment","Comet"]],
       "items":[{"inventoryId":"Ring","baseType":"Gold Ring","explicitMods":["12% increased Cast Speed"]}]},
      {"skills":["Ice Nova","Comet"],
       "items":[["Ring","Amethyst Ring","",[],["+20 to Intelligence"]]]}
    ]

数组物品依次为部位、基底、暗金名或空串、固有词缀、显性词缀。可用 Weapon、Offhand、Weapon2、Offhand2、Helm、BodyArmour、Gloves、Boots、Ring、Ring2、Amulet、Belt、PassiveJewels 等。可选 sign 为每个角色稳定的匿名编号。脚本也会将技能集合、部位、基底、暗金和去掉数值后的词缀完全相同的角色合并，可能合并不同玩家的同款配置。

## 如何读

profiles 是去重后命中人数。每个 slots 部位的 n 是能读到该部位的角色数，bases、uniques、mods 分别统计基底、暗金和显性词条。count 按人数，同角色同位置重复词条计一次。share 为 count/n，owned 比较自己的该位置有没有同名方向。珠宝按角色合并，两个戒指分开，第二套武器单列。跳过附魔、符文和隐式行，词条里的数字统一替成 #，无法判断 T 级、实际数值或复合词缀占几条。暗金固有的显性效果也可能被统计，不能照搬到黄装。魔法装备名称可能连带前后缀。跨格式或跨语言文本无法保证对齐。

例如一半样本用施法速度，而自己没用，先把施法速度列入候选。真正比较时拿能买到的整件装备在本机替换，再检查丢掉的抗性、属性、精魂和触发条件。不要把天梯使用率当成伤害提升。输出没有账号、路径或备注字段，但装备原文仍可能含自定义内容，留在本地使用。
