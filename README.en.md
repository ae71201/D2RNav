[简体中文](README.md) · **English**

# D2RNav

Navigation and monster markers for Diablo II: Resurrected on Windows, HD graphics. Target game build 95039.

Normal, Nightmare and Hell share one solver. When several layouts fit the landing, the solver favors Hell. In the Tower it also checks which stair you left on the previous floor. Until the difficulty is clear, Normal and Nightmare may show the wrong exit or use Hell immunity colors for regular monsters. [Offline route checks](docs/destinations.md)

## [4.5.2](VERSION) · Stable release · [GitHub](https://github.com/gjy991229/D2RNav/releases) · [Gitee](https://gitee.com/garyi7e/D2RNav/releases)

**All 15 packages have been updated.** Replace the old mod folder or export your custom profile again with the [4.5.2 editor](developer/D2RNavBuilder.exe).

- All five presets mark the Tree of Inifuss in the Dark Wood and the spawn point of the Smith in the Barracks. The marker stays at his spawn point if he moves. Glacial Trail keeps all three exits when no waypoint spawns.
- In [MapWalk](docs/walking.md), the editor lets you choose solid or dashed lines and adjust their width and opacity. A missing route no longer hides later routes.
- The [editor](developer/README.md) can now export Simplified Chinese automap profiles after you select **Use all originals** for special monster names. It checks custom destination names in every saved language before importing a profile. Exports omit the navigation HUD when area and target filters leave no visible destinations.

All 15 packages and the editor use camera positioning and recover map seeds in all five acts. They preserve the original player definitions and select a monster source according to the active lighting path. The game UI draws both navigation and monster markers. Immunities can change during combat.

All packages and editor exports include `"savepath": "../"` in `modinfo.json` to share the base game's character directory. Back up your saves before updating. The editor leaves all saves in place.

Choose **one ZIP** by navigation mode and language. Each includes monster markers on the automap. The editor is optional.

| Mode | 简体中文 · zhCN | English · enUS | 한국어 · koKR |
|---|---|---|---|
| Full | [zhCN · Full](packages/D2RNav-4.5.2-zhCN-Full.zip) | [enUS · Full](packages/D2RNav-4.5.2-enUS-Full.zip) | [koKR · Full](packages/D2RNav-4.5.2-koKR-Full.zip) |
| Map · Flying | [zhCN · Map](packages/D2RNav-4.5.2-zhCN-Map.zip) | [enUS · Map](packages/D2RNav-4.5.2-enUS-Map.zip) | [koKR · Map](packages/D2RNav-4.5.2-koKR-Map.zip) |
| **Map · Walking** | [zhCN · MapWalk](packages/D2RNav-4.5.2-zhCN-MapWalk.zip) | [enUS · MapWalk](packages/D2RNav-4.5.2-enUS-MapWalk.zip) | [koKR · MapWalk](packages/D2RNav-4.5.2-koKR-MapWalk.zip) |
| Head | [zhCN · Head](packages/D2RNav-4.5.2-zhCN-Head.zip) | [enUS · Head](packages/D2RNav-4.5.2-enUS-Head.zip) | [koKR · Head](packages/D2RNav-4.5.2-koKR-Head.zip) |
| Feet | [zhCN · Feet](packages/D2RNav-4.5.2-zhCN-Feet.zip) | [enUS · Feet](packages/D2RNav-4.5.2-enUS-Feet.zip) | [koKR · Feet](packages/D2RNav-4.5.2-koKR-Feet.zip) |

## Installation

1. Exit the game. Back up and move any existing `mods/D2RNav` directory out of the way. Extract the ZIP into the game's `mods` directory.
2. Verify `mods/D2RNav/D2RNav.mpq/modinfo.json`. The .mpq suffix belongs to a directory of loose files.
3. Launch with `-mod D2RNav -txt`. All modes and languages share this name. Replace the whole folder to switch packages. Avoid merging files from different builds.

To uninstall, remove the folder and the launch arguments. All five presets and editor exports include the original `units.sprite` and `units.lowend.sprite`. If you merge mods manually, use the copies from your chosen package in `data/hd/global/ui/automap/`.

### Startup FAQ

- **Version mismatch warning.** Game builds can vary across servers. If only the build number differs, click **Continue** to play as usual. To hide the warning, open `mods\D2RNav\D2RNav.mpq\data\global\dataversionbuild.txt` in your game installation folder and replace the number with your current game build number.
- **Crash on startup.** Update your graphics driver to the latest version and try again.
- **Game window unresponsive on first launch.** Give the game time to compile shaders. This can take anywhere from a few seconds to several tens of seconds.

## Modes

- **Full** points towards off-screen targets and marks visible targets with diamonds. It reserves space above the lower HUD.
- **Map** and **MapWalk** follow the automap in the center, upper-left or upper-right position. Closing the map hides both navigation and monster markers.
- **MapWalk** draws one line per visible destination, without arrows. Distant labels sit near the point where the line meets the map edge. Long routes appear in sections. You may still need to steer around small obstacles, monsters or temporarily blocked doors.
- **Head** and **Feet** place directions above or below your character.

The editor defaults and the standard packages use 80% scale for navigation labels, arrows and monster markers. Monster positions retain the original map projection.

Standard packages show directions to the Summoner, Nihlathak, Radament, Izual and Lam Esen’s Tome. Izual and the Summoner are marked at their spawn points. They hide navigation arrows and labels only for Blood Raven, the Countess, Andariel, the Cow King and Mephisto. Area entrances and live monster markers remain visible. The editor uses the same settings on first launch and reset. In the updated editor, open Targets → Hidden and uncheck any of these five bosses to restore its directions.

Navigation points to the spawn locations of Lilith and Uber Izual. A marker for Uber Duriel appears only when the map seed confirms he spawns in the entrance room. Nearby monster markers still track live positions. In the editor, open **Targets** and select **Quest** to rename, recolor or hide each of these directions independently.

Pixel1024 uses the original automap icons. The standard preset shows a red dot only for errors. Monster markers follow automap visibility. Arrows show direction and cannot route around walls. Navigation may take time to acquire a position after loading.

Red borders mark Dolls, Souls and Moon Lords. The editor lets you rename or hide individual labels, change colors, or export navigation alone. The Cow King name is hidden by default. A confirmed King has a red boss marker with gold horns. Empty modifier and immunity columns disappear together, leaving the crown and any named aura visible. Ordinary followers use regular dots. In the Secret Cow Level, hollow rings mark where ordinary cows were last seen as you walked or teleported away. Positions persist off screen, refresh on return, and clear on loading or leaving the area. A ring cannot confirm whether a cow is still alive or at that location.

## 怪物标签说明 · Monster Label Guide · 괴물 표식 안내

<details>
<summary>展开示例与对照表 · Show examples and tables · 예시 및 대조표 보기</summary>

**Monster type (aura) ｜ Modifiers ｜ Immunities**

- 简中 `恶(审)|诅电|火冰`
- English `D(Cv)|CuLt|FiCo`
- 한국어 `악(선)|저번|화냉`

All three examples describe a demon with Conviction, Cursed and Lightning Enchanted, immune to fire and cold. Read the last two fields from left to right. In `Lt|Fi`, the monster is lightning enchanted and immune to fire. In `Fi|Lt`, the roles are reversed.

The type and parenthesized aura appear only when available. Multiple entries in a field run together. A single empty modifier or immunity field shows `无`, `–` or `무`. If both are empty, both fields and their separators disappear. Immunities may change during combat.

### Monster types

The four groups below Demon have their own labels. Other demons use `D`.

| English Name | 简中 | English | 한국어 |
|---|:---:|:---:|:---:|
| Demon | 恶 | D | 악 |
| Dark Spearwoman / Vile Lancer / Dark Lancer / Black Lancer / Flesh Lancer | 枪 | Sp | 창 |
| Balrog / Pit Lord / Venom Lord | 翅 | W | 날 |
| Blunderbore / Gorebelly / Mauler / Urdar | 兽 | B | 야 |
| Flesh Spawner / Stygian Hag / Grotesque | 母 | M | 모 |

### Auras

| English Name | 简中 | English | 한국어 |
|---|:---:|:---:|:---:|
| Fanaticism | 狂 | Fa | 광 |
| Conviction | 审 | Cv | 선 |
| Concentration | 专 | Cn | 집 |

### Monster modifiers

| English Name | 简中 | English | 한국어 |
|---|:---:|:---:|:---:|
| Cursed | 诅 | Cu | 저 |
| Multiple Shots | 多 | MS | 다 |
| Stone Skin | 石 | St | 돌 |
| Lightning Enchanted | 电 | Lt | 번 |
| Fire Enchanted | 火 | Fi | 화 |
| Cold Enchanted | 冰 | Co | 냉 |

### Immunities

| English Name | 简中 | English | 한국어 |
|---|:---:|:---:|:---:|
| Immune to Physical | 物 | Ph | 물 |
| Immune to Magic | 魔 | Mg | 마 |
| Immune to Lightning | 电 | Lt | 번 |
| Immune to Fire | 火 | Fi | 화 |
| Immune to Cold | 冰 | Co | 냉 |
| Immune to Poison | 毒 | Po | 독 |

### Special monster names

The first three labels have red borders. The Cow King label is hidden by default. “Clone” distinguishes Baal’s double from Baal.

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

[Package hashes](packages/SHA256SUMS) · [Windows editor](developer/D2RNavBuilder.exe) · [Editor guide in Chinese](developer/README.md) · [Build notes](docs/project.md)


## License

Copyright (c) 2026 D2RHub contributors. The original code and documentation use the [MIT license](LICENSE). Game assets, trademarks, fonts and third-party materials remain the property of their respective owners. This project is unaffiliated with the game publisher.
