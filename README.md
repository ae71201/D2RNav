**简体中文** · [English](README.en.md)

# D2RNav

《暗黑破坏神 II：重制版》地狱难度导航 MOD。支持 **Windows · 游戏构建 95039 · 高清画面**。无需打开地图即可查看目标方向和小站位置。

**交流反馈 QQ 群 1070676143** · [版本记录](docs/CHANGELOG.md) · [GitHub 发布页](https://github.com/gjy991229/D2RNav/releases/tag/v2.2.1) · [Gitee 国内下载](https://gitee.com/garyi7e/D2RNav/releases/tag/v2.2.1)

## 玩家下载 · [2.2.1](VERSION)

2.2.1 修复了边缘版在多个目标靠近时，石阵等近点文字反复横跳的问题。

**按显示位置选一行，再按导航语言选一列，只需下载一个 ZIP。** 三种模式均提供国服松岗、英文和韩文。每个 ZIP 都是完整的 MOD，无需下载源码、运行 EXE 或复制配置文件。

| 模式 | 国服松岗 · 默认 | English | 한국어 | 启动参数 |
| --- | --- | --- | --- | --- |
| **边缘版** | [D2RNavEdge.zip](packages/D2RNavEdge.zip) | [Edge-enUS](https://github.com/gjy991229/D2RNav/releases/download/v2.2.1/D2RNavEdge-enUS.zip) | [Edge-koKR](https://github.com/gjy991229/D2RNav/releases/download/v2.2.1/D2RNavEdge-koKR.zip) | `-mod D2RNavEdge -txt` |
| **头顶版** | [D2RNavHead.zip](packages/D2RNavHead.zip) | [Head-enUS](https://github.com/gjy991229/D2RNav/releases/download/v2.2.1/D2RNavHead-enUS.zip) | [Head-koKR](https://github.com/gjy991229/D2RNav/releases/download/v2.2.1/D2RNavHead-koKR.zip) | `-mod D2RNavHead -txt` |
| **脚下版** | [D2RNavFeet.zip](packages/D2RNavFeet.zip) | [Feet-enUS](https://github.com/gjy991229/D2RNav/releases/download/v2.2.1/D2RNavFeet-enUS.zip) | [Feet-koKR](https://github.com/gjy991229/D2RNav/releases/download/v2.2.1/D2RNavFeet-koKR.zip) | `-mod D2RNavFeet -txt` |

没有语言后缀的三个 ZIP 使用**国服松岗译名**，例如“萝格营地”“黑色荒地”“传送点”。英文版文件名含 `-enUS`，韩文版含 `-koKR`。语言后缀只用于下载时区分文件，**不要加到启动参数里**。切换游戏语言不会改变导航文字，换语言请替换对应的 MOD 包。

三种模式使用相同的区域识别和目标数据。边缘版用箭头指向远处目标，进入中央投影范围后用菱形标出位置。头顶版与脚下版将箭头和标签集中显示在角色上方或下方。

## 安装与切换

1. 核对游戏构建号，退出游戏并备份存档。三个模式使用 `savepath: "../"`，共用存档。
2. 将 ZIP 内的 `mods` 文件夹合并到游戏根目录。以边缘版为例，安装后应有 `Diablo II Resurrected/mods/D2RNavEdge/D2RNavEdge.mpq/modinfo.json`。这里的 `.mpq` 是文件夹。
3. 将表中对应的整组参数填入启动器的额外命令行参数，或追加到快捷方式目标末尾。建议先用地狱难度离线角色进入野外检查。
4. 不同模式可以分目录安装，每次只加载一个。切换时退出游戏，替换整组启动参数。请勿混合各包的 `data` 目录或叠装覆盖相同着色器的其他 MOD。

**更新或更换同一模式的语言、样式**时，先备份并移走该模式的旧目录，再解压新包。MOD 作者导出的自定义包和仓库成品使用相同的安装目录与启动参数，直接合并会互相覆盖。恢复仓库样式时，重新安装上表的对应 ZIP。

卸载时移除启动参数并移走对应的 MOD 目录。从旧版或实验包迁移时，按上表换用新目录和启动参数。

## 导航效果

- **小站**显示为紫色，抵达后变绿。冰冷之原的空心箭头先指向小站所在房间，收到附近的小站信号后再指向精确位置。
- **边缘版**沿用 M 的中央投影。1920 × 1080 时默认范围为 856 × 506 像素，箭头与文字分开显示。
- 三种模式统一使用 21px 单行标签，默认微软雅黑，黑底不透明度为 72%。
- **头顶版和脚下版**在五座主城内隐藏。箭头指向目标，遇到墙壁仍需自行绕行。

下图是仓库成品的离线渲染示意，展示国服松岗边缘版在库拉斯特商场的七个目标。实际游戏画面可能有所不同。

![国服松岗边缘版 · 库拉斯特商场](docs/waypoints.png)

[查看英文版效果](docs/edge-enUS.png) · [查看韩文版效果](docs/edge-koKR.png)

## 排查与反馈

- 野外没有提示时，先检查目录层级和启动参数，再核对游戏构建号及难度。普通和噩梦难度暂未支持。切换场景时，如果定位信号还未到达或相互矛盾，导航会暂时隐藏。
- [发布页的 SHA256SUMS](https://github.com/gjy991229/D2RNav/releases/download/v2.2.1/SHA256SUMS) 包含全部九个 ZIP 的校验值。[仓库内的校验文件](packages/SHA256SUMS) 对应三个默认松岗包。使用自定义包时，请以该包作者提供的校验值为准。
- 反馈问题时请注明包的来源、模式、版本号、区域、分辨率和复现步骤。离线回放无法覆盖所有游戏场景和显卡组合。

## 仅供 MOD 作者和维护者

- [独立样式生成器](developer/README.md)可离线预览并导出自定义 MOD。生成器和编辑配置单独保存在开发端，给玩家只发导出的 ZIP。
- [项目构建与验证](docs/project.md)说明如何从源码维护导航逻辑、[按区域配置目标](config/README.md)和构建三个成品包。

## 开源范围

Copyright (c) 2026 D2RHub contributors。原创代码与文档沿用 [MIT](LICENSE)。游戏资源、商标、字体及第三方内容的权利归各自权利人，安装包中的相关内容不适用本项目的 MIT 授权。项目与游戏官方无关联。安装需要自备对应游戏。
