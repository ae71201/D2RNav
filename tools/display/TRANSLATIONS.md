# 游戏译名与导航目标

[translation_keys.json](translation_keys.json) 按导航 ID 保存游戏字符串 `Key`。现有 169 个可命名目标中，163 个能关联到游戏译名，含仅用于预览的迪亚波罗。成品和生成器默认读取同一份国服松岗表，生成器支持下列内置译名，用户改名只覆盖当前语言。共用名称的七座古墓在游戏译名后追加 1 到 7 的序号。石阵和真墓采用下表中的补译。超级督瑞尔和超级衣卒尔使用独立的导航名称。

| 导航语言 | ID 140 | ID 162 |
| --- | --- | --- |
| [简体中文](locales/zhCN.json) | 石阵 | 真墓 |
| [国服松岗](../../config/locales/sgCN.json) | 石阵 | 真墓 |
| [繁體中文](locales/zhTW.json) | 石陣 | 真墓 |
| [English](locales/enUS.json) | Cairn Stones | True Tomb |
| [한국어](locales/koKR.json) | 돌기둥 | 진짜 무덤 |

## 国服松岗

`sgCN` 是 Jcy 扩展翻译表中的独立字段。生成器把它保存为一套简体中文译名，与游戏原版 `zhCN` 和松岗繁体 `sgTW` 区分。内置表来自本机 Jcy 的 `config/ext/` 下 `levels.json`、`monsters.json`、`objects.json`、`npcs.json` 和 `item-names.json`，运行时无需安装 Jcy。内置表去掉诸如 `[23/53/85]` 的区域等级后缀，并给 ID 66–72 的“塔·拉夏的古墓”追加序号。

共 169 个名称，其中 117 项与原版简中不同。例如流亡者营地对应萝格营地，黑色沼泽对应黑色荒地，毁灭的神庙对应残破神殿。ID、类别、导航计算与隐藏状态都不随译名变化。

## 自定义导入

可在“目标管理”中导入[六个预览目标的五套译名示例](examples/game-translation.json)。支持游戏 JSON 数组，也支持以游戏键为外层属性名的 Jcy 对象格式。对象内若另有 `Key`，必须与外层键完全相同。导入的自定义译文保留原有等级标注，请先核对再采用。

```json
[
  {"id": 5036, "Key": "Forgotten Tower", "zhCN": "被遗忘的高塔", "sgCN": "遗忘之塔", "enUS": "Forgotten Tower"},
  {"id": 803, "Key": "Ruined Temple", "zhCN": "毁灭的神庙", "sgCN": "残破神殿", "enUS": "Ruined Temple"}
]
```

两条记录按 `Key` 分别对应导航 ID 20 和 94。游戏表中的 `id` 标识字符串行，和导航 ID 属于不同的编号系统。英文译文也可能与 `Key` 不同，例如牛场的键是 `Moo Moo Farm`，英文显示为 `The Secret Cow Level`。导入时会将不换行空格转换为普通空格，保留单词间隔。

## 对应关系

| 游戏文本文件 | 导航 ID | 依据 |
| --- | --- | --- |
| `levels.json` | 1–136 | 用 `global/excel/levels.txt` 的 `Id` 查 `LevelName`，再精确匹配字符串键。排除传送提示和进入场景的整句文本。 |
| `monsters.json` | 141、142、143、145、147、154、157、163、166、168、170 | 核对怪物名称与 `monstats.txt` 的 `NameStr`，女伯爵和母牛之王分别使用唯一对应的 `The Countess` 和 `The Cow King`。铁匠使用 `The Smith`，召唤者使用 `Summoner`，莉莉丝使用 `Lilith`。 |
| `npcs.json` | 153、155 | 冰封安雅使用 `Drehya`，首领尼拉塞克使用 `Nihlathak`。城镇 NPC 另有 `Nihlathak Town`。 |
| `objects.json` | 146、150、156、159、161、164、167 | 核对 `objects.txt` 的 `Name`。艾尼弗斯之树使用 `Inifuss`。宝箱使用特殊宝箱对应的小写 `chest`，保留与 `Chest` 的区别。小站使用 `Waypoint`。 |
| `item-names.json` | 144、151、152、158、160、165 | 怀特使用 `objects.txt` 中的 `wirt's body`。其余按 `misc.txt` 和 `weapons.txt` 中的物品名键匹配任务物品，避免套用容器名。 |
| `item-names.json` | 169 | 蓝·依森之书按 `bbb` 或 `LamTome` 匹配。 |

### 共用键与手动项

- `Tristram` 同时对应 38 和 136。`Sewers Level 1` 对应 47 和 92，`Sewers Level 2` 对应 48 和 93。每个导航 ID 可以单独设置。
- `Tal Rasha's Tomb` 对应 66–72。游戏原文没有古墓序号，保留原短名或逐个填写可区分七座古墓。
- 140“石阵”指向整组石柱。游戏有六个独立的 `Stone…` 键，不能确定其中某一根能代表石阵。
- 148 和 149 分别标记两只和一只超级箱。共用的宝箱键无法区分数量，保留独立名称。
- 162“真墓”指向本局推算出的正确入口。七座古墓共用的地点名无法表达真假，任务日志中的提示句也不适合作为目标名。
- 171“超级督瑞尔”和 172“超级衣卒尔”在游戏中共用普通首领的 `Duriel`、`izual`。保留独立导航译名，防止批量导入时丢失“超级”前缀。可在目标管理中单独改名。

采用韩文译名时，所有文字使用同一套 Malgun Gothic 常规体。“简中短名”沿用仓库原来的短名表。其他语言的自定义文件仍可按键导入，未覆盖的名称沿用原来的短名。

### 历史资源核对记录

映射基于仓库的[导航短名](../../config/locales/zhCN.json)、[目标配置](../../config/targets.json)和本地 D2rHub 的游戏表副本。逐行比对了 ActivityBeta2、ActivityBeta2Final 和 ActivityBeta3 的 `data/global/excel/levels.txt` 与 `config/original/local/` 下的五份翻译 JSON。三套测试资源的 136 个区域键一致，149 个不同的字符串键在每套资源中均唯一命中。物品及对象键另查 JcyInventoryMymod 的 Excel 表。以上资源仅用于核对，运行配置器无需读取其他仓库。

若游戏更新，先复查各区域的 `LevelName` 和特殊目标的物件、怪物或物品关联，再修改映射表。每项的值是字符串数组，键区分大小写，同一 ID 可关联多个游戏键。单项最多 40 个字符，全表最多 320 种字符，详见[显示配置器](README.md)。
