# Wayfinder 双适配器 D3D12 管线检查

只读已安装的 SHAD 或离线编译产物，按硬件适配器创建 PSO。工具不启动游戏，不执行着色器，不改安装目录。编译产物和报告均写入 `artifacts/WayfinderCompat/pso/`。

### 运行

在 D2RNav 根目录使用 PowerShell。需要 Python 3.10+、VS 2022 Community 的 x64 C++ 工具和 Windows SDK。首次运行自动编译 `probe.cpp`，修改 VS 安装路径时调整 `build.cmd`。

```powershell
$python = Join-Path $env:USERPROFILE '.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe'
$check = 'scripts/wayfinder/compat/pso/check.py'
$base = 'artifacts/WayfinderCompat'
& $python -B $check
& $python -B $check --graphics
& $python -B $check --round-robin --name hd13 "$base/original/combined.dxil" "$base/precomputed/combined.dxil" "$base/portable/combined.dxil"
& $python -B $check --round-robin --name core128 "$base/core128/original/combined.dxil" "$base/core128/portable/combined.dxil"
& $python -B $check --round-robin --name core128-i64 "$base/core128/precomputed/combined.dxil"
& $python -B $check --round-robin --name portable "$base/portable/combined.dxil"
```

- 无参数时检查本地普通版 WayfinderHD13 和 D2PathMaster 安装目录的 `cs_light_grid_c.bin` 与 `cs_light_bin_c.bin`，主计算着色器必须与本地 HD13、PathMaster200Review 快照一致。可用 `--mods` 指定其他 mods 目录。
- 计算输入支持按 HD13 资源布局生成的独立最终 DXIL 容器或单入口计算 SHAD 文件。后者直接使用自身的绑定掩码。独立 DXIL 使用 `artifacts/WayfinderHD13/pipeline/cs_light_bin_c.bin` 里的掩码，不用于检查任意其他布局。
- `--graphics` 使用 `artifacts/WayfinderSplit/` 已构建的纯导航着色器。两条粒子路径分别使用 HD13 既有的 309 组 VS 和 PS 配对，覆盖全部 288 个改写 PS 以及 21 个对照。HD 另测 6 个 compose 和 1 个透明合成组合。共 625 组／适配器。顶点输入、目标数量及类型由签名重建，浮点目标使用 RGBA16F，采样数 1。覆盖此测试布局，不代表覆盖游戏全部渲染状态、HDR、深度格式、驱动或实际像素。
- 默认按厂商、设备 ID 和驱动版本去重，取各组首个非软件适配器。可重复指定 `--adapter 0 --adapter 1`，索引以 `inventory` 为准。没有测试 AMD 时不得从其他显卡推断已兼容。
- `--name` 指定报告文件名，不带扩展名。只要有一项创建失败就返回退出码 1，同时保留各次 HRESULT。包含旧 HD13 的矩阵在不支持 FP64 的设备上应能复现失败。验收新候选时单独运行，要求所有目标设备返回 0。

### 计时与特性

默认三次，`--repeats` 可改次数。默认在同一设备实例下重复创建同一个 PSO。计算模式加 `--round-robin` 会逐轮轮换着色器顺序，在不同硬件间交替，并给每个样本单独启动进程和创建设备。以 `CreateComputePipelineState` 或 `CreateGraphicsPipelineState` 调用前后的单调时钟差记录毫秒，排除文件读取、设备及根签名创建。未传入应用端缓存，没有清除系统或驱动缓存。不能把该时间当作冷启动耗时、GPU 每帧执行耗时或 FPS。

记录完整字节码的 SHA-256、大小、格式、着色器模型和 SFI0 位域。三项重点掩码分别为 0x1（FP64）、0x20（双精度扩展）、0x8000（INT64）。旧 DXBC 缺少 SFI0 时记为 null，此时结合反汇编和硬件结果检查。设备报告包含 DXGI 驱动版本、D3D12 OPTIONS 的双精度能力及 OPTIONS1 的 64 位整数能力。着色器模型从 6.8 向下查询。
