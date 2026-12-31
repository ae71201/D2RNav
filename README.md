**简体中文** · [English](README.en.md)

# D2RNav

《暗黑破坏神 II：重制版》导航 MOD。支持 **Windows · 游戏构建 95039 · 高清画面**。可以在小地图上看步行路线，也可以用全屏、头顶或脚下的箭头查看目标方向和小站位置。

普通、噩梦和地狱共用一套推算。多个布局都符合落点时，优先保留地狱路线。高塔连续下楼时还会核对上一层离开的楼梯。若证据不足，普通和噩梦仍可能指错出口，普通怪物也可能暂用地狱免疫色。[三难度离线验证](docs/destinations.md)

**交流反馈 QQ 群 1070676143** · [版本记录](docs/CHANGELOG.md) · [GitHub 发布页](https://github.com/gjy991229/D2RNav/releases) · [Gitee 国内下载](https://gitee.com/garyi7e/D2RNav/releases)

## [4.5.2](VERSION) · 正式版 · 三种语言，15 个标准包

**15 个标准包均已更新。** 请整体替换旧目录，使用自定义配置的玩家请用 [4.5.2 编辑器](developer/D2RNavBuilder.exe) 重新导出。

- 五种预设都新增黑暗森林的艾尼弗斯之树和军营的铁匠出生点。铁匠移动后标记不跟随。冰河路径未生成小站时，仍显示三个出入口。[目标与译名](docs/destinations.md#当前源码的目标与通道)
- [小地图步行](docs/walking.md)可在编辑器中调整实线或虚线、粗细和不透明度。个别目标缺少路径时，其余路线仍能显示。
- [编辑器](developer/README.md)修复了简中小地图在「管理特殊怪物名称 → 全部用原名」后导出失败的问题。导入配置前会检查各语言的自定义目标名称。区域和目标筛选后没有可显示目标时，导出会省去导航 HUD。

标准包和自定义编辑器均采用相机定位和五幕取种，保留游戏原有的八职业 JSON。导航和怪物标记在游戏 UI 层绘制。怪物数据按可用的渲染路径读取，可在四档 VFX 光照间切换。短暂缺失的词缀会尝试补全。破免等实时变化仍可能更新显示。

按导航位置和文字语言**下载一个 ZIP** 即可，无需运行编辑器。简中包默认使用国服松岗译名。

| Mode | 简体中文 · zhCN | English · enUS | 한국어 · koKR |
|---|---|---|---|
| 全屏 | [zhCN · Full](packages/D2RNav-4.5.2-zhCN-Full.zip) | [enUS · Full](packages/D2RNav-4.5.2-enUS-Full.zip) | [koKR · Full](packages/D2RNav-4.5.2-koKR-Full.zip) |
| 小地图 · 飞行 | [zhCN · Map](packages/D2RNav-4.5.2-zhCN-Map.zip) | [enUS · Map](packages/D2RNav-4.5.2-enUS-Map.zip) | [koKR · Map](packages/D2RNav-4.5.2-koKR-Map.zip) |
| **小地图 · 步行** | [zhCN · MapWalk](packages/D2RNav-4.5.2-zhCN-MapWalk.zip) | [enUS · MapWalk](packages/D2RNav-4.5.2-enUS-MapWalk.zip) | [koKR · MapWalk](packages/D2RNav-4.5.2-koKR-MapWalk.zip) |
| 头顶 | [zhCN · Head](packages/D2RNav-4.5.2-zhCN-Head.zip) | [enUS · Head](packages/D2RNav-4.5.2-enUS-Head.zip) | [koKR · Head](packages/D2RNav-4.5.2-koKR-Head.zip) |
| 脚下 | [zhCN · Feet](packages/D2RNav-4.5.2-zhCN-Feet.zip) | [enUS · Feet](packages/D2RNav-4.5.2-enUS-Feet.zip) | [koKR · Feet](packages/D2RNav-4.5.2-koKR-Feet.zip) |

## 安装与切换

1. 退出游戏。若已有 `mods/D2RNav`，先备份并移走旧目录，避免留下旧玩家灯。将所选 ZIP 解压到游戏根目录下的 `mods`。
2. 确认存在 `mods/D2RNav/D2RNav.mpq/modinfo.json`。其中 `.mpq` 是文件夹，保留松散文件。
3. 启动参数统一为 `-mod D2RNav -txt`。更换版本、模式或语言时整体替换目录，避免混用不同包的文件。卸载时移走该目录并移除启动参数。

五种预设和编辑器导出均附带原版 `units.sprite` 和 `units.lowend.sprite`。手动合并其他模组时，请用所选包中的文件覆盖 `data/hd/global/ui/automap/` 下这两个同名文件。

所有标准包和编辑器导出的 `modinfo.json` 均保留 `"savepath": "../"`，与原版共享角色目录。更新前请备份存档。编辑器不会移动或转换存档。

### 启动常见问题

- **提示版本不匹配**。不同服务器的游戏版本号可能不同。如果只是版本号不一致，点击「继续」即可正常使用。要取消提示，可将 `mods\D2RNav\D2RNav.mpq\data\global\dataversionbuild.txt` 中的数字改为当前游戏的构建号。路径从游戏安装目录算起。
- **启动时闪退**。请将显卡驱动更新到最新版本后再试。
- **首次启动时窗口无响应**。游戏需要编译着色器，可能需要几秒到几十秒，请等待编译完成。

## 游戏显示

- **全屏**在限定范围内指向画面外的目标，下方避开技能栏。目标进入视口后，菱形可越过指向边界对准目标。
- **小地图**跟随原生地图位置与范围。中央、左上、右上三种位置均对导航标签和标记做了防抖处理。关图时导航和怪物标记一起隐藏。
- **MapWalk** 只在小地图上使用引导线，不显示方向箭头。各个可见目标分别画线，远处目标的标签靠近路线与地图边缘的交点。长路线分段显示。临时封门、怪物和部分局部障碍仍需自行绕行。
- **头顶、脚下**将方向与名称集中到人物附近。箭头指向目标，遇到墙壁仍需自行绕行。
- 标准包的导航标签、箭头和怪物标记均按编辑器原尺寸的 80% 绘制，怪物投影比例保持 100%。
- 标准包为召唤者、尼拉塞克、罗达门特、衣卒尔和蓝·依森之书指路。衣卒尔和召唤者标记出生点，不跟踪移动和击杀。仅隐藏血鸦、女伯爵、安达莉尔、母牛之王和墨菲斯托的导航箭头与标签，保留区域入口与实时怪物标记。编辑器首次启动和重置时与标准包一致。新版编辑器在「目标管理 → 已隐藏」中勾选这 5 项，取消勾选即可逐项恢复。
- [第五幕红门首领](docs/destinations.md#第五幕红门首领)的导航指向出生点，靠近后由怪物标记显示实时位置。可在编辑器「目标管理 → 任务」中单独改名、改色或隐藏这三个导航目标。
- 四种模式的小地图怪物标记随地图显示，包括位置、王冠、首领和词缀。绑定恶魔交给游戏原生显示。词缀和免疫均为空时不显示“无｜无”及其底板，保留皇冠和有效的光环名称。
- 简中默认用单字标出 21 类特殊怪物。「冥」「鬼」「月」带红色缠绕框。[编辑器](developer/README.md)支持改名、调整显隐和配色，也可以关闭全部怪物显示，单独导出导航。
- 牛场默认隐藏“牛”字。确认品质的牛王显示金角红标和有效词缀，普通随从显示圆点。步行或传送离开时，浅紫色空心圈标出普通牛最后出现的位置。离开地图显示范围后仍保留记录，折返后由实时观察刷新，读图或换区后清空。空心圈无法确认牛是否仍在原处或存活。

## 怪物标签说明 · Monster Label Guide · 괴물 표식 안내

<details>
<summary>展开示例与对照表 · Show examples and tables · 예시 및 대조표 보기</summary>

**怪物类型（光环）｜特殊词缀｜免疫属性**

- 简中 `恶(审)|诅电|火冰`
- English `D(Cv)|CuLt|FiCo`
- 한국어 `악(선)|저번|화냉`

三行都表示一只带有审判光环的恶魔，具有诅咒和闪电强化两种词缀，同时免疫火焰和冰冷。看最后两栏时，`电|火` 表示闪电强化、火焰免疫，`火|电` 表示火焰强化、闪电免疫。

怪物类型和括号内的光环按需显示，同一栏的多个缩写连写。词缀和免疫只有一栏为空时，空栏按语言显示 `无`、`–` 或 `무`。两栏都为空时，省略这两栏和分隔符。破免后，免疫标签可能随战斗状态更新。

### 怪物类型

下表后四组恶魔各有专用标签，其他恶魔使用通用标签「恶」。

| English Name | 简中 | English | 한국어 |
|---|:---:|:---:|:---:|
| Demon | 恶 | D | 악 |
| Dark Spearwoman / Vile Lancer / Dark Lancer / Black Lancer / Flesh Lancer | 枪 | Sp | 창 |
| Balrog / Pit Lord / Venom Lord | 翅 | W | 날 |
| Blunderbore / Gorebelly / Mauler / Urdar | 兽 | B | 야 |
| Flesh Spawner / Stygian Hag / Grotesque | 母 | M | 모 |

### 光环

| English Name | 简中 | English | 한국어 |
|---|:---:|:---:|:---:|
| Fanaticism | 狂 | Fa | 광 |
| Conviction | 审 | Cv | 선 |
| Concentration | 专 | Cn | 집 |

### 特殊词缀

| English Name | 简中 | English | 한국어 |
|---|:---:|:---:|:---:|
| Cursed | 诅 | Cu | 저 |
| Multiple Shots | 多 | MS | 다 |
| Stone Skin | 石 | St | 돌 |
| Lightning Enchanted | 电 | Lt | 번 |
| Fire Enchanted | 火 | Fi | 화 |
| Cold Enchanted | 冰 | Co | 냉 |

### 免疫属性

| English Name | 简中 | English | 한국어 |
|---|:---:|:---:|:---:|
| Immune to Physical | 物 | Ph | 물 |
| Immune to Magic | 魔 | Mg | 마 |
| Immune to Lightning | 电 | Lt | 번 |
| Immune to Fire | 火 | Fi | 화 |
| Immune to Cold | 冰 | Co | 냉 |
| Immune to Poison | 毒 | Po | 독 |

### 特殊怪物名称

前三项默认带红色缠绕框。母牛之王的名称默认隐藏。表中的 Clone 用于区分巴尔分身和本体。

| English Name | 简中 | English | 한국어 |
|---|:---:|:---:|:---:|
| Undead Stygian Doll | 冥 | Doll | 뼈우상 |
| Burning Soul | 鬼 | Soul | 영혼 |
| Moon Lord | 月 | Moon | 달군주 |
| Andariel | 安 | Andariel | 안다리엘 |
| Duriel | 督 | Duriel | 두리엘 |
| Mephisto | 墨 | Mephisto | 메피스토 |
| Diablo | 波 | Diablo | 디아블로 |
| Baal | 巴 | Baal | 바알 |
| Izual | 衣 | Izual | 이주알 |
| Blood Raven | 鸦 | Raven | 핏빛큰까마귀 |
| Griswold | 格 | Griswold | 그리스월드 |
| Radament | 罗 | Radament | 라다먼트 |
| The Summoner | 召 | Summoner | 소환사 |
| Nihlathak | 尼 | Nihlathak | 니흘라탁 |
| The Smith | 铁 | Smith | 대장장이 |
| Hephasto The Armorer | 海 | Hephasto | 헤파스토 |
| The Cow King | 牛 | CowKing | 젖소왕 |
| Baal (Clone) | 分 | Clone | 바알분신 |
| Talic | 塔 | Talic | 탈릭 |
| Madawc | 马 | Madawc | 마도크 |
| Korlic | 科 | Korlic | 콜릭 |

</details>

## 排查与反馈

- 加载后可能需要等待定位。Pixel1024 标准包仅在异常时显示红点。编辑器启用详细状态后，还可用橙色表示尚未定位、蓝色表示暂无可画目标。四种模式均使用原版地图图标。
- 反馈时请附包名、区域、分辨率和复现步骤。离线校验无法覆盖所有游戏场景和显卡组合。

[15 个标准包校验值](packages/SHA256SUMS) · [下载编辑器](developer/D2RNavBuilder.exe) · [编辑器与翻译说明](developer/README.md) · [项目构建与验证](docs/project.md)


## 开源范围

Copyright (c) 2026 D2RHub contributors。原创代码与文档沿用 [MIT](LICENSE)。游戏资源、商标、字体及第三方内容的权利归各自权利人，安装包中的相关内容不适用本项目的 MIT 授权。项目与游戏官方无关联。安装需要自备对应游戏。
