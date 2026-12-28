[简体中文](README.md) · **English**

# D2RNav

Navigation and monster markers for Diablo II: Resurrected on Windows, HD graphics. Target game build 95039.

Normal, Nightmare and Hell share one solver. When several layouts fit the landing, the solver favors Hell. In the Tower it also checks which stair you left on the previous floor. Until the difficulty is clear, Normal and Nightmare may show the wrong exit or use Hell immunity colors for regular monsters. [Offline route checks](docs/destinations.md)

## [4.5.0](VERSION) · Stable release · [GitHub](https://github.com/gjy991229/D2RNav/releases) · [Gitee](https://gitee.com/garyi7e/D2RNav/releases)

**MapWalk** adds walking routes to the automap. Follow the lines through doorways and across bridges. Routes update as you move, including when you take a wrong turn or retrace your steps. Choose **Map** if you prefer arrows.

**If you use one of the 12 original 4.4.0 packages, you can keep it installed.** To switch to walking, download MapWalk in your language. For a custom setup, choose Map in the [4.5.0 editor](developer/D2RNavBuilder.exe), select **Layout → Follow minimap → Navigation type → Walking**, and export again.

All 15 packages and the editor use camera positioning and recover map seeds in all five acts. They preserve the original player definitions and select a monster source according to the active lighting path. The game UI draws both navigation and monster markers. Immunities can change during combat.

All packages and editor exports include `"savepath": "../"` in `modinfo.json` to share the base game's character directory. Back up your saves before updating. The editor leaves all saves in place.

Choose **one ZIP** by navigation mode and language. Each includes monster markers on the automap. The editor is optional.

| Mode | 简体中文 · zhCN | English · enUS | 한국어 · koKR |
|---|---|---|---|
| Full | [zhCN · Full](packages/D2RNav-4.5.0-zhCN-Full.zip) | [enUS · Full](packages/D2RNav-4.5.0-enUS-Full.zip) | [koKR · Full](packages/D2RNav-4.5.0-koKR-Full.zip) |
| Map · Flying | [zhCN · Map](packages/D2RNav-4.5.0-zhCN-Map.zip) | [enUS · Map](packages/D2RNav-4.5.0-enUS-Map.zip) | [koKR · Map](packages/D2RNav-4.5.0-koKR-Map.zip) |
| **Map · Walking** | [zhCN · MapWalk](packages/D2RNav-4.5.0-zhCN-MapWalk.zip) | [enUS · MapWalk](packages/D2RNav-4.5.0-enUS-MapWalk.zip) | [koKR · MapWalk](packages/D2RNav-4.5.0-koKR-MapWalk.zip) |
| Head | [zhCN · Head](packages/D2RNav-4.5.0-zhCN-Head.zip) | [enUS · Head](packages/D2RNav-4.5.0-enUS-Head.zip) | [koKR · Head](packages/D2RNav-4.5.0-koKR-Head.zip) |
| Feet | [zhCN · Feet](packages/D2RNav-4.5.0-zhCN-Feet.zip) | [enUS · Feet](packages/D2RNav-4.5.0-enUS-Feet.zip) | [koKR · Feet](packages/D2RNav-4.5.0-koKR-Feet.zip) |

## Installation

1. Exit the game. Back up and move any existing `mods/D2RNav` directory out of the way. Extract the ZIP into the game's `mods` directory.
2. Verify `mods/D2RNav/D2RNav.mpq/modinfo.json`. The .mpq suffix belongs to a directory of loose files.
3. Launch with `-mod D2RNav -txt`. All modes and languages share this name. Replace the whole folder to switch packages. Avoid merging files from different builds.

To uninstall, remove the folder and the launch arguments. **Map and MapWalk** include the original `units.sprite` and `units.lowend.sprite`. If you merge mods manually, use the copies from your chosen package in `data/hd/global/ui/automap/`.

## Modes

- **Full** points towards off-screen targets and marks visible targets with diamonds. It reserves space above the lower HUD.
- **Map** and **MapWalk** follow the automap in the center, upper-left or upper-right position. Closing the map hides both navigation and monster markers.
- **MapWalk** draws one line per visible destination, without arrows. Distant labels sit near the point where the line meets the map edge. Long routes appear in sections. You may still need to steer around small obstacles, monsters or temporarily blocked doors.
- **Head** and **Feet** place directions above or below your character.

The editor defaults and the standard packages use 80% scale for navigation labels, arrows and monster markers. Monster positions retain the original map projection.

Standard packages show directions to the Summoner, Nihlathak, Radament, Izual and Lam Esen’s Tome. Izual and the Summoner are marked at their spawn points. They hide navigation arrows and labels only for Blood Raven, the Countess, Andariel, the Cow King and Mephisto. Area entrances and live monster markers remain visible. The editor uses the same settings on first launch and reset. You can enable named boss directions manually.

Navigation points to the spawn locations of Lilith and Uber Izual. A marker for Uber Duriel appears only when the map seed confirms he spawns in the entrance room. Nearby monster markers still track live positions. In the editor, open **Targets** and select **Quest** to rename, recolor or hide each of these directions independently.

Pixel1024 uses the original automap icons. The standard preset shows a red dot only for errors. Monster markers follow automap visibility. Arrows show direction and cannot route around walls. Navigation may take time to acquire a position after loading.

Red borders mark Dolls, Souls and Moon Lords. The editor lets you rename or hide individual labels, change colors, or export navigation alone. The Cow King name is hidden by default. A confirmed King has a red boss marker with gold horns. Empty modifier and immunity columns disappear together, leaving the crown and any named aura visible. Ordinary followers use regular dots. In the Secret Cow Level, hollow rings mark where ordinary cows were last seen as you walked or teleported away. Positions persist off screen, refresh on return, and clear on loading or leaving the area. A ring cannot confirm whether a cow is still alive or at that location.

[Package hashes](packages/SHA256SUMS) · [Windows editor](developer/D2RNavBuilder.exe) · [Editor guide in Chinese](developer/README.md) · [Build notes](docs/project.md)


## License

Copyright (c) 2026 D2RHub contributors. The original code and documentation use the [MIT license](LICENSE). Game assets, trademarks, fonts and third-party materials remain the property of their respective owners. This project is unaffiliated with the game publisher.
