# Pixel1024 标准包发布构建

目标游戏版本为 3.4.95039。构建沿用根目录 VERSION、标准目录 D2RNav/D2RNav.mpq、存档路径 ../ 和启动参数 `-mod D2RNav -txt`。这是独立的本地构建入口，不会修改编辑器、已有发行包或游戏安装。4.5.2 每种语言提供五份预设，共 15 个 ZIP。所有包使用同一模组名，安装时只选一份，切换时整体替换目录。

下表为 4.5.2 的文件清单。[与同批 EXE 比对](../../docs/project.md#本地复建)

| 模式 | 导航位置 | 关闭地图时 | 文件数 |
|---|---|---|---:|
| Map | 中央或左、右小地图，飞行箭头 | 同时隐藏怪物和导航 | 155 |
| MapWalk | 中央或左、右小地图，步行引导线 | 同时隐藏怪物和导航 | 155 |
| Full | HUD 屏幕方向和边缘 | 保留导航 | 160 |
| Head | 角色上方，Y 为 0.347 | 保留导航 | 160 |
| Feet | 角色下方，Y 为 0.597 | 保留导航 | 160 |

所有标准包均包含原版图标投影、实时怪物、免疫和词缀、1024 个共用位置槽及亮紫色历史圈。牛场仅缓存普通牛的位置。牛王和王冠怪只保留实时显示，离开后不生成历史圈。实时点优先，超容量时无法保证所有历史点都能保留。正常定位不显示状态码，异常保留红点。所有包都保留原版最终合成，不增加游戏绘制命令。

所有模式随包提供 95039 原版 `data/hd/global/ui/automap/units.sprite` 和 `units.lowend.sprite`。手动合并时用所选包覆盖这两个同名文件，其他地图贴图保持不变。标准包与编辑器共用 [assets/automap](assets/automap) 中的两张原图，构建时校验 SHA-256。

## MapWalk 与 Map

[release.py](release.py) 的 `PRESETS` 包含 MapWalk，[profiles.py](profiles.py) 的 `MODES` 仍为四种显示布局。步行预设调用 `source(language, "Map", walking=True)`，并单独构建步行 BIN。同一语言的两个小地图包仅 `cs_light_bin_c.bin` 和 `ps_ui_p.bin` 内容不同。表、目标、怪物和语言资源共用。切换方式请整包替换。详见[步行路径与地形校验](../../docs/walking.md)。

## Radeon 掌机的标签尺寸

Ryzen Z1 Extreme 驱动 32.0.23044.19 上曾报告两个故障。创建 BIN 管线时，驱动可能在编译动态向量下标时崩溃。即使管线创建成功，从同一字的四个字节中取目标编号也可能只读对最高字节的宽度。

UI 的 `widths.hlsli` 仍是原始尺寸来源。构建 BIN 时，[portable.py](../bin_full/compute/portable.py) 将其转换成宽、高各 44 个 `uint` 的标量表，每字存四项。先保存目标标志字，再从它读取宽高。避让已排好的文字时可以使用缓存宽度，生成覆盖掩码时必须重新按标志字查宽度。编辑器的完整和纯导航模板也使用这两个表。修改生成器后用 `python -m tools.grid.bundle` 更新本地资源。

构建时 [validate_captions](../bin_full/compute/lighting.py) 检查最终 DXIL 的两次宽度读取和一次高度读取。英文版将 43、45、65、167 从低到高放在同一字中时，预期半宽依次为 51、87、87、55。驱动验收要分别检查管线创建和地图边缘的完整标签，特别是 `Valley of Snakes`。

## 免疫分色

当前 Pixel 的 BIN 和 Grid 统一写入怪物包版本 `0x4d570403`。实时普通点的低 23 位保存坐标，第 23–29 位传递类别索引，第 30 位标记实时普通牛。第 31 位表示牛场历史，历史点的存储格式不变。新版 UI 也能读取 `0x4d570402`，此时按第 24–29 位的地狱免疫掩码显示普通点。旧版 UI 无法读取新版怪物包，请成套更新 BIN、Grid 和 UI 着色器。

基础免疫分色优先保留地狱颜色。导航包第 18 字高 3 位记录已排除难度。只有导航包通过校验、已定位、与怪物包同帧且已排除地狱时，才切换到普通或噩梦颜色。仅剩普通和噩梦两档时，只显示两档共有的基础免疫。难度未明时，普通或噩梦可能暂时显示地狱才有的免疫。等距普通点沿用旧版较小地狱免疫掩码优先的规则。精英实时词缀和牛场历史圈仍沿用各自的信号。

## Grid 的跨帧怪物数据

Grid 从 T48 读回上一帧的怪物包。普通怪、词缀和牛场历史会重复读取同一批头字段。[怪物计算](compute/monster/monster.hlsli)借用尚未写入标题宽度的 `kinds`，由 27 个线程各读一个字。缓存范围为 M0–7、M80–87、M104–111、M262–263 和 M895，其他位置继续从原包读取。

空帧判断在缓存填充前，必须直接读取 M82。第一批缓存使用者位于 `assignSignals` 后的组同步之后。`cowAppend` 完成、前缀和阶段同步后才可将空间交回标题处理。BIN 的历史读取和 T44、T48 的数据格式不变。

## 本地复建

使用 Windows x64、Python 3.12、Windows SDK 10.0.26100.0 及系统 D3DCompiler。在仓库根目录运行以下命令。构建工具默认从 artifacts/grid/studio 读取已有的 shader_tool.exe 及配套 DLL，原版着色器来自 artifacts/vfx-stock-95039/native。可通过 `--assembler` 与 `--native` 改用本机其他目录。需要 95039 的 cs_light_bin_c.bin、cs_light_grid_c.bin、ps_global_attenuation_p.bin、vs_ui_v.bin 和 ps_ui_p.bin。这五份原版着色器和构建程序不包含在本目录内。

```powershell
python -B -m unittest tools.pixel.test_release tools.pixel.test_wave8_geometry
python -B -m unittest tools.pixel.test_walk_fixed tools.pixel.test_walk_portals tools.pixel.test_walk_outdoor
python -B -m tools.pixel.release --jobs 3
python -B -m tools.pixel.verify
```

默认输出到 `artifacts/v<版本号>/pixel`，编译和验收可使用相同的 `--out` 指向新的临时目录。shaders 内有各语言和预设展开后的 ui.hlsl，packages 内有 zhCN、enUS、koKR 各 5 个 ZIP、manifest.json 和 SHA256SUMS。验收会核对输入、目录结构、压缩包内容、着色器签名、简中 Map 和三语 MapWalk 的固定基线。改动基线时应先复测，再更新 [verify.py](verify.py) 的指纹。

## 给编辑器适配者

- [profiles.py](profiles.py) 的 `source(language, mode)` 返回标准预设的像素源码和 b7 图形字节。自定义构建可使用 `assemble` 传入对应的导航字形、宽度和怪物图形。当前目录提供标准预设，不实现桌面配置界面。界面比例、样式和模式定义在 [settings.hlsli](ui/settings.hlsli) 中。
- 四模式共用 [geometry.hlsl](ui/geometry.hlsl) 和 [overlay.hlsl](ui/overlay.hlsl)，必须配套更新 VS、PS 和还原程序。Wave8 仅见一条竖边时先严格校验图集与投影高度。补偿仅在原生地图锚点附近启用，允许角落小地图的图标与 HUD 分别缩放。平移离开锚点后仍保留原严格校验。
- 投影矩阵提供比例时按实际投影检查边距。只有裁剪坐标时按锚点、上下端点、图标相对跨度和 UV 筛选。平坦插值的高度符号传递角落布局，−3、−4 标记让 PS 通过原始横坐标和 UV 恢复宽度。详见[单竖边与控件还原](../../docs/wave8-edge-rounding.md)。
- 7 个 PS 共用 [restore.hlsli](ui/restore.hlsli) 还原误扩展的普通 UI。1、2、4 号绘制导航。其余变体由 [link.py](link.py) 在原版指令前裁切，0 号保持纯色，3、5、6 号将还原后的 UV 传给原版坐标变换和采样。接入编辑器时需同时打包 restore.hlsli。Map 开启牛场缓存时也按原尺寸导出两张图。
- [transport.hlsli](ui/transport.hlsli) 校验 T44 和 T48，按帧选择 BIN 或 Grid。牛场混合状态 M82 的第 16 位同时决定两个来源各自的覆盖坐标，预筛选与精绘必须保持一致。[markers.hlsli](ui/markers.hlsli) 使用相同的空间索引，保留屏幕边缘的历史圈。
- T44 固定从 (32,12) 交错写入，保留完整牛场扩展。DLSS 下视口可能小于纹理，写入端按全屏 UV 步长检查视口，读取端按纹理尺寸检查容量。两端均要求至少 288×168，使用相同的固定坐标。修改时同步更新 [GA 写入端](attenuation.hlsl) 和 UI 读取端，并一起重建。
- [compute/build.py](compute/build.py) 提供 BIN 和 Grid 构建逻辑。每种语言的飞行预设共用一份 BIN，步行使用独立 BIN，同语言的五份预设共用 Grid。地图和取种直接使用 [Wayfinder](../../scripts/wayfinder/core) 源码，导航入口、通用怪物逻辑和照明链接器与 [BIN 基线](../bin_full/compute) 共用。Pixel1024 保留独立的布局、相机和牛场缓存实现。不要把旧的计算程序、旧帧格式或其他模式的宽度表混入成品。
- [release.py](release.py) 的 `files_for` 给出每个模式的文件集合。公共 147 项资源按 assets/common.json 校验，信号资源单独固定在 assets/signals.zip。Full、Head、Feet 额外使用两张 HUD 字体图集和三份布局。Head、Feet 采用半高面板。Map 使用内嵌字体，韩文按非透明范围压紧字形，保留原始基线与字符间距。
- [assets](assets) 内每种语言的 labels.bin 是起始表和每像素两位的导航字体，double.bin 是 HUD 的双倍字体数据，markers.bin 提供怪物图标和文字，layout.json 中记录表长和 21 个怪物标题的占位宽度。导航标签表、字体与计算端尺寸必须一起更新。

实机验收仍需确认中央、左上、右上地图，键鼠和手柄，开关地图及分辨率变化，普通菜单字体，普通牛远距离历史圈与返场清理，以及牛王和王冠怪实时显示与离开后消失。离线编译、管线创建和回放不等于上述实机验收。
