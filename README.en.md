[简体中文](README.md) · **English**

# D2RNav

D2RNav shows directions to exits, quest locations and waypoints in **Diablo II: Resurrected** without requiring the automap. This release targets **Windows, game build 95039, HD graphics and Hell difficulty**.

[GitHub release](https://github.com/gjy991229/D2RNav/releases/tag/v2.2.1) · [Gitee mirror](https://gitee.com/garyi7e/D2RNav/releases/tag/v2.2.1) · [SHA-256 checksums for all nine ZIPs](https://github.com/gjy991229/D2RNav/releases/download/v2.2.1/SHA256SUMS) · [Report an issue](https://github.com/gjy991229/D2RNav/issues)

## Download 2.2.1

Version 2.2.1 fixes a jump in nearby Edge labels when several targets are close together.

**Pick a layout and a label language, then download one ZIP.** Each ZIP is a complete mod. Players only need that ZIP and a compatible game installation.

| Layout | English | 한국어 | 简体中文 · Songgang | Launch arguments |
| --- | --- | --- | --- | --- |
| **Screen edge** | [Edge-enUS](https://github.com/gjy991229/D2RNav/releases/download/v2.2.1/D2RNavEdge-enUS.zip) | [Edge-koKR](https://github.com/gjy991229/D2RNav/releases/download/v2.2.1/D2RNavEdge-koKR.zip) | [D2RNavEdge.zip](packages/D2RNavEdge.zip) | `-mod D2RNavEdge -txt` |
| **Above the character** | [Head-enUS](https://github.com/gjy991229/D2RNav/releases/download/v2.2.1/D2RNavHead-enUS.zip) | [Head-koKR](https://github.com/gjy991229/D2RNav/releases/download/v2.2.1/D2RNavHead-koKR.zip) | [D2RNavHead.zip](packages/D2RNavHead.zip) | `-mod D2RNavHead -txt` |
| **Below the character** | [Feet-enUS](https://github.com/gjy991229/D2RNav/releases/download/v2.2.1/D2RNavFeet-enUS.zip) | [Feet-koKR](https://github.com/gjy991229/D2RNav/releases/download/v2.2.1/D2RNavFeet-koKR.zip) | [D2RNavFeet.zip](packages/D2RNavFeet.zip) | `-mod D2RNavFeet -txt` |

Files without a language suffix use the default Songgang Simplified Chinese names. The `-enUS` and `-koKR` suffixes identify downloads only. **Use the launch arguments exactly as shown** for all three languages. Labels are built into the mod and stay the same when you switch the game language.

## Install, update or switch languages

1. Check your game build, close the game and back up your saves. All three layouts share the original save location through `savepath: "../"`.
2. Extract the ZIP into the game folder, merging the included `mods` folder with the existing one. For Edge, check that `Diablo II Resurrected/mods/D2RNavEdge/D2RNavEdge.mpq/modinfo.json` exists. The `.mpq` entry is a directory.
3. Add the arguments from your row to the launcher’s additional command-line arguments or the shortcut target. Try an offline character in a wilderness area on Hell difficulty.
4. You can install different layouts side by side. Load one at a time. Exit the game before changing the launch arguments.

**To update or change languages**, move the old folder for that layout out of `mods` before extracting the replacement. All languages and custom styles for a given layout share the same installation path. Keep your existing launch arguments. To uninstall, remove the arguments and move the corresponding mod folder out of `mods`.

## What you’ll see

- **Edge** shows arrows for distant targets and diamonds at nearby locations. The 2.2.1 center projection spans 856 × 506 pixels at 1080p. All three layouts use 21px single-line labels on a black background at 72% opacity.
- **Head** and **Feet** show a panel above or below your character. The panel hides in all five towns.
- **Waypoints** appear in purple and turn green on arrival. In the Cold Plains, a hollow arrow points to the estimated room until a nearby waypoint signal supplies the precise location.

Arrows point toward the target. You still need to navigate around walls. The following offline render shows seven targets in the Kurast Bazaar with English labels.

![Edge layout with English labels in Kurast Bazaar](docs/edge-enUS.png)

[Preview Korean labels](docs/edge-koKR.png) · [Preview Songgang Chinese labels](docs/waypoints.png)

## Troubleshooting

Check the folder structure, game build, HD graphics, difficulty and launch arguments. Normal and Nightmare are unsupported. Navigation may briefly disappear during an area transition while the new location is being confirmed. Avoid combining mods that overwrite the same shaders.

Use the release checksums for the nine published files. The [repository checksum list](packages/SHA256SUMS) covers only the three default Chinese packages. If you use a custom ZIP, ask its author for the matching checksum. When reporting a problem, include the package name, source, area, resolution and steps to reproduce it.

## For mod authors

The [Windows style builder](developer/README.md) is available separately in the repository. Its interface and author guide are in Chinese. It previews layouts and exports custom ZIPs. Keep the builder and editable profiles on the development machine. Distribute only the exported ZIP to players.

See [build and validation notes](docs/project.md) and [target configuration](config/README.md) for source builds. Offline replay does not cover every in-game condition or GPU.

## License

Copyright (c) 2026 D2RHub contributors. The original code and documentation use the [MIT license](LICENSE). Game assets, trademarks, fonts and third-party materials remain the property of their respective owners. This project is unaffiliated with the game publisher.
