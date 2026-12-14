# 项目结构与复现

[首页](../README.md) · [导航原理](principles.md) · [性能数据](performance.md)

## 目录和修改入口

| 路径 | 用途 |
| --- | --- |
| [packages](../packages) | 两份可直接使用的 ZIP、逐文件 SHA-256 清单及压缩包摘要 |
| [core](../scripts/wayfinder/core/README.md) | 计算内核、种子模型、区域选择、坐标校准、原生光照合并 |
| [particle](../scripts/wayfinder/particle) | D2RNavP 的面板、字形、箭头和粒子混合 |
| [hd](../scripts/wayfinder/hd) | D2RNavM 的编码、透明合成、地图定位和文字排布 |
| [dual](../scripts/wayfinder/dual) | 两版共同组装、协议参考实现、回放和管线验证 |
| [compat](../scripts/wayfinder/compat/README.md) | 双卡兼容性实验和设备能力记录 |
| [tools](../tools) | 无游戏环境下的成品验证和重新打包 |

源码保留 Wayfinder 内部目录、资源标识和历史实验编号，以便核对旧版构建。T5 对应 D2RNavP，HD15 对应 D2RNavM。旧版名称只用于追溯。安装和启动使用新名称。

## 从干净检出验证

在仓库根目录运行，推荐 Python 3.12。以下两个脚本只依赖标准库，不启动游戏。重打包必须指定尚不存在的目录。

```powershell
python -B tools/verify.py
python -B tools/repack.py artifacts/repack
```

1. [verify.py](../tools/verify.py) 读取 SHA256SUMS 和两个 JSON 清单，核对 ZIP 根目录、成员、构建号、存档路径和公共计算着色器。P 有 143 个文件，M 有 147 个。
2. [frames.bin](frames.bin) 是 136 个区域各一帧的脱离游戏回放数据。每帧 4096 字节，按小端序读取 1024 个 uint32，仅第 216–255 字携带分箱尾部数据。第 N 区位于 (N−1)×4096。样本选取见 [frames.py](../scripts/wayfinder/dual/frames.py)。
3. 用 [wire.py](../scripts/wayfinder/dual/wire.py) 做编码和解码，对照原始位置、标签及掩码，同时翻转校验位验证拒绝行为。预期 128 个引导帧、276 个目标。其余 8 帧已定位但无目标。此测试不重跑种子搜索或 GPU 绘制。
4. [repack.py](../tools/repack.py) 先验证成品，再展开为 mods 目录并按固定时间戳和路径排序压缩。不同 zlib 版本可能产生不同 ZIP 字节，可进一步比对成员摘要。此过程复用已编译的着色器。

## 完整开发构建

[构建步骤](../scripts/wayfinder/EXECUTION.md)记录原开发环境。只克隆本仓库不能从零重编全部游戏资源。开发构建使用 Windows、VS 2022、Windows SDK 10.0.26100.0、D3D11/12、Python、NumPy、Pillow 和本机字体，重新生成格基还需 python-flint。历史输入和原生场景缓存未随仓库分发。

| 阶段 | 额外输入与检查 |
| --- | --- |
| 计算 | [build.py](../scripts/wayfinder/core/build.py) 需要 artifacts/WayfinderHD13 的冻结输入、原生光照中间代码和工具，先核对 FROZEN 摘要。输出 WayfinderCore |
| 资源 | [package.py](../scripts/wayfinder/dual/package.py) 从核心保留 129 个未改文件，合并 8 个玩家定义及两版挂件。还需历史 T3、W3.1 和本地原生资源 |
| 图形 | 生成字库并构建两个绘制版本，依赖旧版图形测试夹具和原生着色器。WayfinderDual 是历史基线，WayfinderDual2 是本版开发输出 |
| 验收 | 重放双卡捕获、测试尺寸与缩放、重新组装 ZIP、创建管线。变更内核时必须重新捕获并更新对应摘要 |

只修改文字时先查 [catalog.py](../scripts/wayfinder/catalog.py) 和字库生成器。修改位置时检查逻辑坐标和平滑坐标两条路径。修改协议时同步维护 [contract.hlsli](../scripts/wayfinder/core/contract.hlsli)、读取端、编码器和回放样本。开发输出不会自动替换 packages 下的发布快照。

## 性能与测试边界

在 1080p 中央地图六目标的配对回放中，相对原生的额外 GPU 时间中位数如下。两者共享的计算成本没有计入此表。

| 设备 | P | M |
| --- | ---: | ---: |
| RTX 3070 | 0.006 ms | 0.236 ms |
| UHD 770 | 0.096 ms | 6.779 ms |

核显优先试 P。另据[公共计算记录](../scripts/wayfinder/core/RESULTS.md)，UHD 770 第三幕首次取种中位耗时 137.923 ms，切换展示方式无法消除这部分耗时。[表现层对照](performance.md)含关图、中央图、角落图及多种分辨率。数值来自原构建离线测试，不能直接换算游戏帧率。

发布前建议在实际游戏逐项确认五城换局、跨幕传送、同名出口、近似目标、到达判定、战斗高负载和切换地图。报告问题请附构建号、版本、显卡、输出与内部分辨率、地图位置、所在区域和复现步骤，截图请遮盖账号信息。
