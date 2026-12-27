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

数组物品依次为部位、基底、暗金名或空串、固有词缀、显性词缀。可用 Weapon、Offhand、Weapon2、Offhand2、Helm、BodyArmour、Gloves、Boots、Ring、Ring2、Amulet、Belt、PassiveJewels 等。可选 sign 为每个角色稳定的匿名编号。相同编号只计一次。不同编号即使同装也保留。没有编号时按技能、装备、归一化显性词缀、镶嵌和附魔组合去重，仍可能合并不同玩家。

## 如何读

profiles 是去重后命中人数。每个 slots 部位的 n 是能读到该部位的角色数，bases、uniques、mods 分别统计基底、暗金和显性词条。count 按人数，同角色同位置重复词条计一次。share 为 count/n，owned 比较自己的该位置有没有同名方向。珠宝按角色合并，两个戒指分开，第二套武器单列。固有词缀不进 mods，显性词条里的数字统一替成 #，无法判断 T 级、实际数值或复合词缀占几条。暗金固有的显性效果也可能被统计，不能照搬到黄装。魔法装备名称可能连带前后缀。跨格式或跨语言文本无法保证对齐。

例如一半样本用施法速度，而自己没用，先把施法速度列入候选。真正比较时拿能买到的整件装备在本机替换，再检查丢掉的抗性、属性、精魂和触发条件。不要把天梯使用率当成伤害提升。输出没有账号、路径或备注字段，但装备原文仍可能含自定义内容，留在本地使用。

## 识别低频组合

八列数组依次为部位、基底、暗金名、附魔列表、显性列表、符文效果列表、物等、嵌入名称列表。对象支持 socketCount 或 sockets 数组、socketedItems、enchantMods、runeMods。英文 XML 读取 Sockets、Rune、Soul Core、Idol、带标记的效果和 Allocates 行。优先使用完整导出。嵌入名可能包含装备赋予的技能，不要按列表长度推断孔数。

先看 observed 各字段有记录的人数。缺字段为未知，明确的空数组才是已知为空。share 分母仍是部位总人数，缺数据时只作已发现比例。layouts 的 name 是可用 json.loads 读取的单件组合，含 socket_count、inserts、enchants、rune_effects。anoints 从英文 Allocates 提取。helmet_amulet_pairs 按头盔、项链分别计方向，只有两处都读到才入表。天赋树上有该节点不代表已确认来源。

例如检查渡鸦和弧光同装，逐个查 Helmet.layouts 的 inserts，不能把两个单项频率相乘。先在宽样本里找，再回到相同腰带和防御路线。打开原物品看孔、绑定和制作顺序，检查全身遗产限额。天梯出现只能证明有样本，不证明可复制。
