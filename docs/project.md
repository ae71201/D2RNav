# D2RNav 生成规范

[使用说明](../README.md) · [版本记录](CHANGELOG.md) · [发布目录](../packages) · [模式定义](../tools/nav.py)

## 固定名称

一个主分支维护三个模式。[VERSION](../VERSION) 是唯一发布版本号，格式为 `X.Y.Z`。修复递增补丁号，新增功能递增次版本号，不兼容变更递增主版本号。即使只改一个模式，也同步构建三包。发布时用 Git 标签 `vX.Y.Z` 和 [manifest.json](../packages/manifest.json) 区分批次。

| 模式 | 固定安装包 | 包内根目录 | modinfo.name 与 -mod |
| --- | --- | --- | --- |
| edge | D2RNavEdge.zip | mods/D2RNavEdge/D2RNavEdge.mpq/ | D2RNavEdge |
| head | D2RNavHead.zip | mods/D2RNavHead/D2RNavHead.mpq/ | D2RNavHead |
| feet | D2RNavFeet.zip | mods/D2RNavFeet/D2RNavFeet.mpq/ | D2RNavFeet |

- 正式 ZIP、安装目录、`.mpq` 目录、`modinfo.json` 的名称和启动参数必须使用同一个模式名，保持大小写。不追加版本号、日期、难度、实验编号或平台后缀。
- `packages/` 仅保留以上三包、`manifest.json` 和 `SHA256SUMS`。每包独立使用，保留 `savepath: "../"`。实验和临时输出放在 `artifacts/`，不提交到主线。
- 在 [nav.py](../tools/nav.py) 中维护模式名，构建器按路径排序并固定 ZIP 时间戳。清单记录版本、游戏构建号、公共文件与各包差异文件的 SHA-256。核对已下载文件时使用同一次发布的 SHA256SUMS。

## 常用命令

在仓库根目录运行。仅校验成品和重打包需要 Python 标准库，建议 Python 3.12。重打包的目标目录需尚不存在。

```powershell
python -B tools/verify.py
python -B tools/repack.py artifacts/repack-v2
```

源码构建使用 Windows SDK 10.0.26100.0 x64 的 DXC 和 FXC、Pillow（已测 13.0.0）、系统微软雅黑和下述外部开发输入。

```powershell
python -B tools/build.py all
python -B tools/test.py all --built
python -B tools/build.py feet
python -B tools/test.py feet
python -B tools/release.py --gpu
python -B tools/test.py all
```

- `build.py` 接受 `all`、`edge`、`head`、`feet`，写入 `artifacts/build/<选择项>/`。单模式测试读取对应构建目录。`test.py all` 校验正式包，加 `--built` 检查本地全量构建。
- `release.py` 从源码重建三包，校验后统一替换本地正式文件，失败时回滚。加 `--gpu` 会在替换前逐卡创建 D3D12 管线。该命令不安装、不打 Git 标签、不上传。发布前更新 VERSION 和版本记录，检查差异后将源码、三包和清单一起提交。
- 默认外部缓存是相邻的 `D2rHub/artifacts`，也可通过 `WF_CACHE` 指定。需要 `WayfinderHD13/` 中的 `manifest.json`、`native.ll`、`combined.dxil`、`shader_tool.exe`、`ps_transparent_resolve.bin` 和 `mods/WayfinderHD13/WayfinderHD13.mpq/data/hd/shaders/cs_light_bin_c.bin`。GPU 检查另需 `WayfinderHD13/vs_transparent_resolve.bin` 与 `WayfinderCompat/pso/probe.exe`。这些开发输入不随仓库提供。

## 修改入口与回归检查

| 内容 | 维护位置 |
| --- | --- |
| 区域、种子、目标、角色定位 | [core](../scripts/wayfinder/core) 与 [计算编译](../tools/nav_compute.py) |
| 三种模式共享绘制与文字 | [Resolve](../scripts/wayfinder/render/resolve.hlsl)、[标签](../scripts/wayfinder/render/labels.json)、[图形编译](../tools/nav_graphics.py) |
| Head、Feet | [共用面板](../scripts/wayfinder/render/panel.hlsli)，Feet 通过 NAV_PANEL_FEET 将面板下移四分之一视口 |
| Edge | [边缘布局](../scripts/wayfinder/render/edge)，由计算阶段预排标记，透明合成时读取布局，缓存无效时直接绘制 |
| 公共资源 | [common.zip](../scripts/wayfinder/assets/common.zip) 保存三包一致的 119 项资源，根目录为 data/。调整资源时统一更新此文件 |

2.0.0 按 [迁移基线](../scripts/wayfinder/assets/baseline.json) 核对 MU6、PU3、PU4。每包 122 个文件，除模组名及路径外，121 个数据文件逐字节保持不变。后续修改功能先更新 VERSION，保留迁移基线供追溯。所有版本均检查公共资源、Head 与 Feet 共用计算着色器、Edge 独立计算着色器和三套不同的绘制着色器。

[verify.py](../tools/verify.py) 还会回放 136 个历史区域样本，检查目标和协议。2.0.0 在 RTX 3070 和 UHD 770 上核对了 4,968 组新旧绘制结果，1080p 使用已记录的分箱，720p 使用合成分箱。像素差异为零。这些离线结果不覆盖游戏时序、真实 UI 遮挡或所有地图种子。旧粒子和地图方案见 [v1.0.0](https://github.com/gjy991229/D2RNav/tree/v1.0.0)。
