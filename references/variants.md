# 用自己的角色做换装对照

准备同一赛季的 PoB2 英文 XML 或纯导入码文件，选好当前装备、技能和天赋组。把文件放在包外的私人目录，别提交到仓库。脚本不读取网址。只有分享链接时，先在本机把对应角色导出。

复制候选物品的完整英文 PoB 物品文本。游戏剪贴板的分隔线、中文物品文本、交易页面截图不能直接当成 PoB 物品。优先选可查到的实际成品。做单词缀拆解时也要提供整件物品，保留其他属性、品质、符文和基底，确保改动同时反映在工艺元数据和物品正文里。

下面用虚构的两枚普通戒指演示格式。把 JSON 存成 options.json。基础角色必须有 Ring 1 和 Ring 2。

~~~json
{
  "groups": [
    [
      {"id":"cold", "slots":{"Ring 1":"Rarity: NORMAL\nSapphire Ring\nItem Level: 80\nImplicits: 1\n+25% to Cold Resistance"}},
      {"id":"fire", "slots":{"Ring 1":"Rarity: NORMAL\nRuby Ring\nItem Level: 80\nImplicits: 1\n+25% to Fire Resistance"}}
    ],
    [
      {"id":"light", "slots":{"Ring 2":"Rarity: NORMAL\nTopaz Ring\nItem Level: 80\nImplicits: 1\n+25% to Lightning Resistance"}}
    ]
  ]
}
~~~

在 Skill 根目录运行。输出目录必须尚不存在。

~~~sh
python scripts/variants.py ../private/player.xml ../private/options.json --out ../private/codes --limit 64
~~~

得到 base.txt、cold.txt、fire.txt、light.txt、cold+light.txt、fire+light.txt 和 manifest.json。每个 txt 都是一份完整导入码。清单的 cases 列表记录方案 id、所选 options、改动 slots 和对应 file，不含原始装备。

- 同组候选互斥，不同组交叉组合，每组都隐含保持原装备。若两件必须一起换，在同一候选的 slots 内同时填两个位置。不同组不得覆盖同一装备位。每个候选 ID 全局唯一，首位为英文字母或数字，后续可用下划线、连字符，最长 20 字符。
- 组合数是各组「候选数加一」连乘再减一。默认最多 64 个变体，硬上限 256。先选同玩法玩家常用且有报价的几件，别一次把整个市场打进模拟器。
- 支持已装备的 Helmet、Body Armour、Gloves、Boots、Belt、Amulet、Ring 1、Ring 2、Weapon 1、Weapon 2、Weapon 1 Swap、Weapon 2 Swap。不能跨武器类型改变占用格数。更换自带技能、改技能栏或换珠宝天赋请手动另建整套对照。
- 脚本会拦截多条显式亵渎标记、超过三条显式前后缀等明显冲突。复合词缀可能误报，未标记的非法词缀也可能漏过。必须人工核实基底、等级、词缀组、精华、亵渎、品质、符文、唯一限制及技能来源，不能据此断定可制作。

先将原角色和 base.txt 在 Solved Exile 里核对一致，再逐案导入。检查模拟器读到的实际词缀、状态和连法，确认双武器组、属性、精魂、抗性、技能栏、触发和资源循环。使用相同敌人和战斗条件，记录每个方案实际输出与防御，组合方案整套复算。若基础导入不一致、出现不支持的技能或缺失数值，停止该组排名，保留待验证项。

导入码只经过压缩，仍可逆向还原。即使移除了常见身份字段、注释、旧面板和未选装备组，自定义词缀及配置仍可能包含私人信息。只在本机使用，勿公开导入码或上传不明服务。

## 额外栏位

英文装备新增或移除 Zarokh’s Gift、Augmented Flesh 或识别到的额外珠宝孔、技能栏时，脚本拒绝只改物品。请另存完整配置，实际装入合法珠宝或技能，检查天赋、保留、等级和空孔成本，再用 Solved Exile 对比。检测仅覆盖已知英文写法，其他来源手动核对。
