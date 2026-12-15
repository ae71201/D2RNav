# Wayfinder 公共计算底座

> 下文记录 v1 的独立底座及历史回放。当前三模式请使用仓库根目录的 [构建流程](../../../docs/project.md) 和 [计算配置](../../../tools/nav_compute.py)。Edge 与 Head/Feet 需要分别编译。

面向游戏构建 95039，从验证过的 WayfinderHD13 提取。入口为 [kernel.hlsl](kernel.hlsl)，交接字段见 [contract.hlsli](contract.hlsli)。底座完成五幕取种、定位、范围校准、目标生成和缓存，保留原生光照分箱。两个上层版本可以复用同一份成品。实测数据见[回放与性能](RESULTS.md)。

## 兼容主版本

当前只维护一个计算成品。128 线程、接口 574601、地图和光照资源均沿用定稿。主计算着色器使用 SM6.0，最终 SFI0 为 0，已移除 FP64、双精度扩展和 INT64 硬件要求。两种展示层仍分别组装。兼容性结果和限制见[双卡对照](../compat/README.md)及[后续计划](../compat/PLAN.md)。

## 使用成品

构建输出均位于仓库根目录的 `artifacts/WayfinderCore/`。

| 输出 | 用途 |
| --- | --- |
| `WayfinderCore-95039.zip` 或 `core/` | 两者同为以 `data/` 开头的 137 个文件。选其一作为组装新版本的公共资源根目录 |
| `manifest.json` | 记录构建号、接口版本、线程组、基线、DXIL、ZIP 和每个文件的 SHA-256 |
| `combined.dxil` | 已合入原生光照的实际计算内核，供回放和计时。`navigation.dxil` 仅为中间产物 |
| `validation.json` | 完成验证后生成，核对资源、包内 DXIL、回放和计时对应同一个版本 |

包内有 `cs_light_bin_c.bin` 和沿用 HD13 的 `cs_light_grid_c.bin`、五幕地砖和地标、小站、玩家位置标记及构建号。八份玩家 JSON 均从原始角色定义核对，仅在根实体追加半径 47.625 的 `wayfinder_origin`。后续合并角色定义时保留这个组件。不要用任一旧版的角色文件、计算着色器或旧槽位读取逻辑整套覆盖。

这是**供组装的公共资源包**，没有 `modinfo.json`、粒子挂件、图形着色器、字库、传输封包和绘制代码。直接启动不会显示导航。可直接使用已接入本底座的[粒子版和 HD 版](../README.md)。

## 独立构建

在 D2RNav 根目录执行。已用 Windows、Python 3.12、Windows SDK 10.0.26100.0 x64 的 DXC 验证。普通构建使用已生成的 [seed/tables.hlsli](seed/tables.hlsli) 和 [seed/basis.hlsli](seed/basis.hlsli)，Python 侧只需标准库。

```powershell
$python = Join-Path $env:USERPROFILE '.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe'
& $python -X utf8 -B scripts/wayfinder/core/build.py
```

只需要计算内核时加 `--compute-only`，这不会更新资源包及清单。在 Python 构建流程中可直接调用以下入口，获得带 `data/` 的资源根目录。

```python
from scripts.wayfinder.core.build import compile_kernel, package

root = package(compile_kernel())
```

- [build.py](build.py) 只读本机 `artifacts/WayfinderHD13/` 的清单、`native.ll`、`shader_tool.exe`、基线 DXIL 和清单中选出的 MOD 资源。原始角色定义位于 `artifacts/Wayfinder/original/`。这些本地依赖被 Git 忽略，仅检出仓库无法重建。已有资源包可直接用于组装。
- [link.py](link.py) 合入原生光照后，构建脚本重新反汇编检查实际线程组。封装时校验 HD13 的单变体布局和输入摘要。相同输入在本机构建两次得到相同的 ZIP。
- 仅在修改搜索模型时重建表。`& $python -X utf8 -B scripts/wayfinder/core/generate_tables.py` 从 HD13 的 `town.hlsli` 读入原始规则，依赖 NumPy 和 python-flint。可用 `--out` 写到别处后逐字节比较。不要使用 Python 的 `-O`，部分模型检查依赖断言。

- [basis.py](basis.py) 只依赖标准库。变更主房间步数或偏移范围时，运行 `& $python -X utf8 -B scripts/wayfinder/core/basis.py` 更新格基表。构建会重新计算预期表并拒绝过期数据。若步数集合变化，先同步检查窗口和索引。
- [plane.hlsli](seed/plane.hlsli) 在两个 uint 上维护进位、符号扩展和窗口遍历。高位乘积在源码中有精确的 16 位部分积实现。[link.py](link.py) 在最终 DXIL 链接时使用 UMul 的高字。编译器输出形状改变时构建会失败，避免默默生成另一种成品。

## 接口 574601

[bindings.hlsli](bindings.hlsli) 沿用光照阶段的 `b3/b12`、`t5/t8`、`u0/u1`。以分箱 0 的 `bins[0].words` 为基准，下表均为 **32 位字下标**。分箱大小为 256 字。一个坐标字的低 16 位为 X，高 16 位为 Y，单位为子格。

1. 在本次光照调度完成并满足 UAV 同步后读取。要求深度缓冲非空，计数和分箱各至少四项。令 `p = counts[0]`，已用字数为 `(p & 63) + ((p >> 6) & 1023) + ((p >> 16) & 255) + (p >> 24)`。大于 216 时不发布，读取方必须丢弃这一帧，旧状态字可能尚在。没有调度时同样不要复用旧帧。
2. 内核开始写入前清零 `WF_STATUS`，写完后通过内存屏障再发布。仅接受 `(status & 0xfffffffc) == WF_VERSION`，状态取 `status & 3`。这是版本和有效性标记，不能独立证明帧的新旧。
3. 只读取下表的公开字。分箱 0 其余尾部字及分箱 1–3 的 252–255 为私有缓存。后者仅在各自占用不超过 252 字时可写。

| 字 | 常量 | 含义 |
| --- | --- | --- |
| 236 | `WF_STATUS` | `0x57460100` 按位或上状态。0 无有效种子，1 已取种待定位，2 已定位无目标，3 已定位且有目标 |
| 217 | `WF_SEED` | 状态 ≥ 1 时为有效的 32 位种子，数值 0 合法 |
| 225 | `WF_FLAGS` | 位 0–2 为幕号，0 表示未知。位 8–15 为有效掩码，16–23 为近似掩码，24 表示使用了玩家标记。近似掩码是有效掩码的子集 |
| 227 | `WF_POSITION` | 玩家逻辑世界坐标，定位和区域判断使用此值 |
| 228、229 | `WF_FILTERED`、`WF_FRACTION` | 可选平滑位置。228 为整数，229 的低、高半字节分别为 X、Y 的有符号四位补码，符号扩展后各除以 16 再加到整数上。平滑值不参与定位 |
| 239–241 | `WF_AREA`、`WF_ORIGIN`、`WF_SPAN` | 场景 ID、世界原点、宽高。状态 ≥ 2 才可使用场景及玩家位置 |
| 244–251 | `WF_POINTS` | 0–7 槽的局部坐标，直接加原点即世界坐标。没有加一编码，允许 `(0,0)` |
| 252–253 | `WF_IDS` | 每字按低到高四个字节保存标签 ID。第 `i` 槽取 `words[252 + (i >> 2)] >> (8 * (i & 3)) & 255` |

仅状态 3 按有效掩码逐槽读取。保留空槽，遇空不能提前结束，同名入口不能按标签去重。59 区的 0 槽为空，76、78、80、81、92 区有扩展槽。102 区直接输出标签 166 和局部坐标 `(40,65)`。73、108、131–136 区可正常定位且没有目标。四槽压缩、中文名、隐藏条件和到达判定均留给上层。

## 实现与优化

- [调度](seed/dispatch.hlsli) 使用 `8×4×4`，每组实际 128 线程。所有组在全局 `z=0` 的 32 个线程中完成原生光照。导航只有原点组执行。组内以 128 为步长扫描灯光和 961 个格子，以 128 个字覆盖 4096 位占用表。检查采样哈希后才按方向加载规则。
- [表生成](generate_tables.py) 将首幕连续随机序列的模 3 余量并入格基，省去每模型单独派发的 27 组偏移。第三、四幕的 23 个模型省略模数整除 2³² 时不影响观测的后继项。保留 87 个模型和双房间校验。各方向的任务数和校验长度由原始规则生成。
- [候选搜索](seed/invert.hlsli) 按有效对齐方式和模型数分配连续线程段，按剩余搜索半径分配子树。滚动保存上三角矩阵所需的系数，累积候选值。缺格仍按允许范围枚举，完整观测失败时保留第四、五幕逆序重试。搜索超限或多解时不提交新种子。
- [定位](locate.hlsli) 按种子、幕、场景范围和目标校验缓存。出现新地标或小站证据时重新判断，丢失地标时保留同局校准。先尝试相邻区域，再对局部移动允许两子格的舍入间隙。换种清除旧校准和位置历史。[目标表](../../../config/targets.json)决定默认顺序，[目标匹配](map/targets.hlsli)和[帧发布](frame.hlsli)保留重复入口及缺省空位。

## 验收

先正常构建，再依次运行。回放依赖本机 D3D12、支持 SM6.0 的显卡、Pillow、历史场景输入、HD13 模拟器和 `artifacts/PathMaster200Review/replay.exe`。计时还需要 VS 2022 Community C++ 工具链。原有对照程序要在能运行原 HD13 的显卡上调用，核显仅跑新版时按[双卡复核步骤](../compat/RUN.md)读取已冻结的原版结果。不要同时运行其他 GPU 计时程序。

```powershell
$shader = 'artifacts/WayfinderCore/combined.dxil'
& $python -X utf8 -B scripts/wayfinder/core/tests/test.py --shader $shader --quick
& $python -X utf8 -B scripts/wayfinder/core/tests/test.py --shader $shader
& $python -X utf8 -B scripts/wayfinder/core/tests/test.py --shader $shader --variants
& $python -X utf8 -B scripts/wayfinder/core/bench/run.py $shader --rounds 64
& $python -X utf8 -B scripts/wayfinder/core/verify.py
```

[回放说明](tests/README.md)列出了测试分组。仅测试期读取上层的历史目录来建立对照，普通构建不导入图形或数据适配器。[verify.py](verify.py) 重新打开 ZIP，核对实际封装的 DXIL、原始角色差异、场景文件摘要、所有回放和计时记录。
