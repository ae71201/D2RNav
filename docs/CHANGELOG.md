# D2RNav 版本记录

## v2.0.0 · 2026-12-15 · 本地构建，尚未发布到远端

- 统一提供 [D2RNavEdge](../packages/D2RNavEdge.zip) 边缘版、[D2RNavHead](../packages/D2RNavHead.zip) 头顶版和 [D2RNavFeet](../packages/D2RNavFeet.zip) 脚下版。分别沿用 MU6、PU3、PU4 的显示方式，三个模式均无需打开地图。
- 三个模式共用一个版本号。ZIP 文件名、MOD 目录、`.mpq` 目录基名和启动参数中的名称固定一致。同模式更新时只需替换该模式的目录。
- 从 v1.0.0 或实验包迁移时，按[安装说明](../README.md)重新选择模式并更新启动参数。旧版小地图标记的显示方式与边缘版不同。
- 适配游戏构建 95039、高清画面、地狱难度。保留原有存档路径。构建与校验方式见[生成规范](project.md)。

## v1.0.0 · 历史版本

首个公开版本，适配 D2R 95039 地狱难度。两个 ZIP 独立安装，选一个解压到游戏根目录。

- **D2RNavP**（原 WayfinderSeedT5）用 `-mod D2RNavP -txt`，在头顶显示箭头和中文目标，五城隐藏。
- **D2RNavM**（原 WayfinderHD15）用 `-mod D2RNavM -txt`，支持中央及左右小地图，关图隐藏。
- 旧版用户请切换目录和启动参数。保留原有存档路径。此次仅调整包名、目录和 modinfo，未修改计算或绘制程序。
- 已复核两包共 290 个文件及 136 个区域样本。依据原构建的双卡离线测试，超宽屏粒子可能裁切，极低分辨率可能缺失地图标记。尚未在游戏内完成验收。

[安装与排错](https://github.com/gjy991229/D2RNav/tree/v1.0.0#readme) · [Gitee 仓库](https://gitee.com/garyi7e/D2RNav/releases/tag/v1.0.0) · [SHA-256](https://github.com/gjy991229/D2RNav/blob/v1.0.0/packages/SHA256SUMS)
