# 公共核心离线回放

在仓库根目录运行。测试只读 HD13、历史地图库和模拟器，输出保存在 `artifacts/WayfinderCore/tests`。同一时间只运行一个 GPU 程序，避免干扰性能测量。

```powershell
$python = Join-Path $env:USERPROFILE '.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe'
$shader = 'artifacts/WayfinderCore/combined.dxil'
& $python -B scripts/wayfinder/core/tests/test.py --shader $shader --quick
& $python -B scripts/wayfinder/core/tests/test.py --shader $shader
& $python -B scripts/wayfinder/core/tests/test.py --shader $shader --variants
```

- `--quick` 使用开发集和留出集各一张地图，覆盖四种状态、136 区、五城、同名入口、地标切换和两次实机截图取种。
- 默认回放 24,631 帧。开发集和独立留出集各 64 个种子，每个种子遍历 136 区。另测小站灯光延迟、换种、移动、空目标、定位失效和恢复。零种子与无种子分开断言。
- `--variants` 单独测试第一幕无锚点和补锚点、四五幕主副房间组合、反序、随机步骤偏移、缺格、不同灯光起始序号和半格对齐。
- 将 `--shader $shader` 换成 `--reference-only` 可单独校验 HD13 基线。初次运行从真实计算着色器生成基线。缓存键包含 DXIL、回放程序和逐帧输入的 SHA-256。候选每次重新运行。
- `report*.json` 按帧统计，失败时记录前 20 个差异。数组中前者为期望、后者为实测。`candidate-*.bin` 与 `reference-*.bin` 按输入顺序存储分箱 0 的第 216 至 255 个字，每帧 40 个小端无符号 32 位数。

旧 HD 的四槽展开和旧编号校正只用于测试期望。候选按八个独立槽逐一核对有效位、近似位、标签和局部坐标，保留空槽与重复入口。第四幕已测通行点按精确目标检查。图形绘制、实际游戏调度和 GPU 时间不在此测试范围内。
