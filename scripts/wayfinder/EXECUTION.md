# Wayfinder 双版本构建与验收

适用于 95039 的 D2RNavP 和 D2RNavM。[接口和屏内传输说明](README.md) · [实测结果](dual/RESULTS.md)

## 离线重建

在 D2RNav 根目录运行。普通重建直接复用已验证的 WayfinderCore，避免重编计算内核。历史 T3、W3.1、HD13、原生着色器、上一批 WayfinderDual 基线和双卡捕获均来自本机被 Git 忽略的 artifacts。只检出源码无法生成这批包。本机使用 Python 3.12、NumPy、Pillow、微软雅黑、Windows SDK 10.0.26100.0、VS 2022 Community、D3D11 和 D3D12。

```powershell
$python = Join-Path $env:USERPROFILE '.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe'
function Invoke-WayfinderStep {
    & $python -B -X utf8 @args
    if ($LASTEXITCODE -ne 0) { throw "Wayfinder step failed $args" }
}
Invoke-WayfinderStep scripts/wayfinder/dual/package.py --resources-only
Invoke-WayfinderStep scripts/wayfinder/dual/frames.py
Invoke-WayfinderStep scripts/wayfinder/dual/resample.py
Invoke-WayfinderStep scripts/wayfinder/dual/widths.py
Invoke-WayfinderStep -m unittest discover -s scripts/wayfinder -v
Invoke-WayfinderStep -m unittest -v scripts.wayfinder.dual.test_frames scripts.wayfinder.dual.test_package
Invoke-WayfinderStep scripts/wayfinder/particle/check.py
Invoke-WayfinderStep scripts/wayfinder/particle/check.py --intel
Invoke-WayfinderStep scripts/wayfinder/particle/resolutions.py
Invoke-WayfinderStep scripts/wayfinder/hd/check.py
Invoke-WayfinderStep scripts/wayfinder/hd/check.py --replay-only --intel
Invoke-WayfinderStep scripts/wayfinder/hd/stress.py
Invoke-WayfinderStep scripts/wayfinder/hd/stress.py --intel
Invoke-WayfinderStep scripts/wayfinder/hd/resolutions.py
Invoke-WayfinderStep scripts/wayfinder/hd/resolutions.py --intel --skip-build
Invoke-WayfinderStep scripts/wayfinder/dual/package.py
Invoke-WayfinderStep scripts/wayfinder/dual/pso.py
Invoke-WayfinderStep scripts/wayfinder/dual/verify.py
```

两项 GPU 计时按顺序运行。只重建图形用 particle/check.py --build-only 和 hd/link.py。复用已编译的 HD 着色器加 --replay-only。粒子 --legacy 和 --t4 仅供历史基线重放。普通重建无需启动游戏、安装 MOD 或执行历史发布脚本。

## 检查点

| 阶段 | 验收依据 |
| --- | --- |
| [资源预检](dual/package.py) | 验证计算成品、接口和双卡报告，137 个底座文件中 129 个原样保留。8 个角色各保留 47.625 定位标记并追加该版本的专属挂件和依赖。检查五幕小站、地标与城镇资源引用 |
| [回放抽取](dual/frames.py) | 比对两张卡的正式内核捕获，导出完整 136 区和 68 帧补充样本。每帧 4096 字节，仅填充分箱 0 的 216–255 字。[参考编码器](dual/wire.py)独立检查掩码、坐标、重复入口、低位优先、损坏及截断 |
| [粒子](particle/check.py) | 直接消费公共结果。按实际有效槽构造 T4 面板参考，检查图形范围、目标数、字边以及不透明度。五城、无效、过载和无目标帧不得出现叠加 |
| [HD](hd/check.py) | 逐位读取透明合成后的实际场景纹理。对照完整布局，检查中央及左右地图、关图、空槽、校验失败、角色缺失及占用 216/217 边界。HD14 与 HD15 使用同一批底座帧 |
| [缩放回放](hd/stress.py) | 在透明合成与地图合成之间插入双线性采样，以同一批像素输入比对 HD14 和 HD15。覆盖第 4、75–83、100–102 区。此步骤使用 hd/check.py 生成的本地测试程序源码 |
| [HD 尺寸](hd/resolutions.py)与[粒子尺寸](particle/resolutions.py) | 复核两卡常用原生和缩放档位，分别测试地图开关、左右小地图、粒子文字及箭头裁切。最终核对脚本将 11 个常用原生尺寸和 7 组缩放列为两版共同比较项 |
| [打包](dual/package.py) | 检查修改的图形变体、未改动的原生部分和资源清单。核对每项 SHA-256、ZIP 根目录和解压目录内容。追加 --check 可只读复核 |
| [成品管线](dual/pso.py) | 先复核 ZIP，再读取两个 mods 目录的实际 SHAD。每张卡分别创建共享的两个计算管线与 625 个图形组合，报告绑定 ZIP 和着色器摘要 |
| [交付核对](dual/verify.py) | 比对双卡图形回放、输入捕获、核心、管线结果及 ZIP 摘要，写入 validation.json |

输出根为 artifacts/WayfinderDual2（本地输出）。mods 目录和 ZIP 均按 mods/版本名/版本名.mpq 组织。两个版本分开使用，不能把同名着色器叠加。变更底座时重新生成[双卡捕获与验证资料](compat/RUN.md)，同步核对 [frames.py](dual/frames.py) 的内核摘要和 [targets.hlsli](core/map/targets.hlsli) 的槽位含义。

## 游戏内验收

离线回放通过后仍需验证游戏启动和实际调度。建议在 95039 上分开启动两包，检查五城换局、小站跨幕、密集战斗、不同缩放和地图开关。优先检查 59、66–72、78、80、92、102、106、110 区的入口、重名和到达状态。HD 复查高亮场景顶边、动态分辨率、遮挡和 HDR。核显重点观察第三幕首次取种及换局时的停顿。AMD 需独立复核。
