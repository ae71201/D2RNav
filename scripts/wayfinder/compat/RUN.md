# 兼容性验收复跑

在 D2RNav 根目录使用 PowerShell，脚本和报告均在本机保留。依赖 Windows SDK 10.0.26100.0 x64、VS 2022 Community、Python 3.12、Pillow、历史地图与本地 HD13、T3 和 WayfinderSplit 产物。默认不同 GPU 任务顺序执行。所有测试离线进行，无需启动游戏。原始场景资产及本机实验输入由 Git 忽略，单独检出仓库无法重放。

## 正式底座

先按[底座说明](../core/README.md)执行正常构建、三项回放、64 轮计时和资源校验。已打包的主 CS 与网格分别测试创建，包含旧版的失败矩阵另行保存。

```powershell
$python = Join-Path $env:USERPROFILE '.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe'
$dir = 'scripts/wayfinder/compat'
$work = 'artifacts/WayfinderCompat'
$shaders = 'artifacts/WayfinderCore/core/data/hd/shaders'
& $python -X utf8 -B "$dir/test_plane.py" -v
& $python -X utf8 -B "$dir/pso/check.py" --round-robin --name release "$shaders/cs_light_bin_c.bin" "$shaders/cs_light_grid_c.bin"
& $python -X utf8 -B "$dir/pso/check.py" --graphics
& $python -X utf8 -B "$dir/runtime/check.py" --adapter nvidia --coverage full --variants --tag hd13-full
& $python -X utf8 -B "$dir/runtime/release.py" --adapter nvidia
& $python -X utf8 -B "$dir/runtime/release.py" --adapter intel
& $python -X utf8 -B "$dir/verify_release.py"
```

使用已冻结的旧 128 线程内核作为同版本对照。RTX 先运行两个内核并输出基准，Intel 再读取相同输入摘要的基准。若缺少 `core128/original/combined.dxil`，先按下一节重建。核显上不能运行旧版，故不报告相对旧版的 Intel 配对增幅。可另加 `--against portable` 用同卡的普通 32 位部分积路径做交错对照。

核对正式验证结果（本地输出）时同时查看 DXIL、ZIP 和运行时报告的哈希。原始采样在 `artifacts/WayfinderCompat/runtime/release/<内核 SHA 前 16 位>/<显卡>-full-variants-release/samples.csv`。GPU 每条时间戳只计 Dispatch 和 UAV 屏障。创建单独按墙钟计时，不把缓存加载时间、文件读写或回读计入 GPU 耗时。

## 旧版和实验矩阵

这里的 `original` 是改动前的各自基线。`precomputed` 移除 FP64、保留 INT64。`portable` 使用 16 位部分积合成两个 32 位字。`extended` 在相同语义下使用 DXIL UMul 高字，和本次正式包一致。实验生成只写 `artifacts/WayfinderCompat`。包含旧版的 PSO 对照在本机返回非零退出码，确认只有预期的旧版 Intel 失败。正式验收命令应返回零。

```powershell
& $python -X utf8 -B "$dir/experiment.py"
& $python -X utf8 -B "$dir/snapshot128.py"
& $python -X utf8 -B "$dir/pso/check.py"
& $python -X utf8 -B "$dir/pso/check.py" --round-robin --name hd13 "$work/original/combined.dxil" "$work/precomputed/combined.dxil" "$work/portable/combined.dxil"
& $python -X utf8 -B "$dir/pso/check.py" --round-robin --name core128 "$work/core128/original/combined.dxil" "$work/core128/portable/combined.dxil"
& $python -X utf8 -B "$dir/pso/check.py" --round-robin --name core128-i64 "$work/core128/precomputed/combined.dxil"
& $python -X utf8 -B "$dir/pso/check.py" --round-robin --name core128-extended "$work/core128/extended/combined.dxil"
& $python -X utf8 -B "$dir/runtime/check.py" --adapter nvidia --coverage full --variants --tag hd13-full
foreach ($adapter in 'nvidia','intel') {
    foreach ($variant in 'precomputed','portable') {
        & $python -X utf8 -B "$dir/runtime/check.py" --adapter $adapter --coverage full --variants --shader "$work/$variant/combined.dxil" --tag "$variant-full" --timeout 1200
        & $python -X utf8 -B "$dir/runtime/core128.py" --adapter $adapter --coverage full --variants --variant $variant
    }
    & $python -X utf8 -B "$dir/runtime/core128.py" --adapter $adapter --coverage full --variants --variant extended --against portable
}
& $python -X utf8 -B "$dir/verify.py"
```

本机对照检查两个厂商，工具也允许以 `--adapter amd` 执行回放，必须先取得相同参数下的参考结果。图形与计算 PSO 的 DXGI 适配器选择和输入布局见[管线说明](pso/README.md)。不同机器不能共用驱动 PSO 缓存。要求严格冷启动的数据应单独准备独立缓存环境。

## 留档与回滚

旧底座目录（本地输出）含定稿时的源码压缩包、137 项公共资源 ZIP、清单、DXIL、回放与计时记录。旧版只用于其他支持 FP64 的设备或回归。若需恢复，先将该目录内的源码和资源分别展开到独立目录，校验清单后让组装任务切回旧版，避免覆盖后续开发。兼容包和旧包都没有单独可启动的 modinfo.json。
