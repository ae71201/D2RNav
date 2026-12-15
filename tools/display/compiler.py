"""Compile only a Resolve PS. All user inputs are typed and validated before codegen."""
from functools import lru_cache
from pathlib import Path
import re
import sys

import d3dcompile
import styles
import typeface

HERE = (Path(sys._MEIPASS) / "tools/display" if getattr(sys, "frozen", False)
        else Path(__file__).resolve().parent)
WF = HERE.parents[1] / "scripts/wayfinder"
SOURCE = WF / "core"
RENDER = WF / "render"
# Used only by independent SDK-based reference tests.
FXC = Path("C:/Program Files (x86)/Windows Kits/10/bin/10.0.26100.0/x64/fxc.exe")
SHADER_FILES = {name: folder / name for folder, names in (
    (HERE, ("overlay.hlsl", "text.hlsli", "adaptive.hlsli", "central.hlsli",
            "adaptive_edge.hlsli", "adaptive_panel.hlsli")),
    (RENDER, ("target.hlsli", "offset.hlsli", "projection.hlsli")),
    (WF, ("receiver.hlsli", "display.hlsli")),
    (SOURCE, ("contract.hlsli",)),
) for name in names}
_INCLUDE = re.compile(r'^[ \t]*#[ \t]*include[ \t]+"([^"\r\n]+)"[ \t]*$', re.MULTILINE)


def color(hexcode):
    return "float3(" + ",".join(f"{b/255:.8f}" for b in bytes.fromhex(hexcode[1:])) + ")"


def settings(s):
    mode = s["mode"]
    macros = {key.upper(): color(s[key]) for key in styles.TINTS if key != "background"}
    macros.update(PAPER=color(s["background"]), PAPER_ALPHA=s["backgroundAlpha"]/100,
                  TEXT_ALPHA=s["textAlpha"]/100, MARK_ALPHA=s["markerAlpha"]/100,
                  HIDE_TOWN=int(s["hideTown"]), HIDE_ARRIVED=int(s["hideArrived"]),
                  HIDE_TARGETS=int(bool(s["hidden"])),
                  TEXT_ON=int(s["showText"] and s["textAlpha"] > 0),
                  MARKER_ON=int(s["showMarker"] and s["markerAlpha"] > 0),
                  ARROW_SIZE=s["arrowSize"]/100, MARK_SIZE=s["markerSize"]/100,
                  STROKE=s["stroke"]/10, HOLLOW=int(s["estimate"] == "hollow"),
                  WAYPOINT_ID=f"{styles.WAYPOINT}u")
    for key, macro in [("corners", "CORNERS"), ("arrowShape", "ARROW"), ("markerShape", "GROUND")]:
        macros[macro] = styles.CHOICES[key].index(s[key])
    if mode != "edge":
        cols = s["columns"]
        px, py = styles.CELL[0]+s["gapX"], styles.CELL[1]+s["gapY"]
        rows = (styles.CAPACITY+cols-1)//cols
        macros.update(COLS=f"{cols}u", PITCH=f"float2({px}.,{py}.)", PANEL_SCALE=s["scale"]/100,
                      ANCHOR=f"float2({s['x']/1000},{s['y']/1000})",
                      PANEL_BOUNDS=f"float2({cols*px/2+1},{(rows-1.5)*py+16})")
    if mode == "edge":
        macros.update(EDGE_RANGE=f"float2({s['rangeX']/100},{s['rangeY']/100})",
                      EDGE_OFFSET=f"float2({s['offsetX']/1000},{s['offsetY']/1000})")
        # Preserve exact M reference coefficients in the default palette.
        for name, rgb in {"normal":".52,.87,1.", "quest":"1.,.77,.25",
                          "waypoint":".65,.58,1.", "arrived":".09,.83,.46", "background":".023,.038,.052"}.items():
            if s[name].upper() == styles.defaults(mode)[name]:
                macros["PAPER" if name == "background" else name.upper()] = f"float3({rgb})"
    lines = [f"#define {name} {val}" for name, val in macros.items()]
    if s["hidden"]:
        # guideLabel is a byte. Cover the entire domain even before readTarget
        # validates an ID. This uses at most eight SM5 immediate constant rows.
        mask = [0]*8
        for target in s["hidden"]:
            mask[target >> 5] |= 1 << (target & 31)
        words = ",".join(f"0x{bits:08x}u" for bits in mask)
        lines += ["static const uint hiddenMask[8]={" + words + "};",
                  "bool targetHidden(uint id){return (hiddenMask[id>>5] & (1u<<(id&31)))!=0;}"]
    lines.append("bool boss(uint id){return " + "||".join(f"id=={v}" for v in styles.BOSSES) + ";}")
    lines.append("bool mission(uint id){return id>=140u||" +
                 "||".join(f"id=={v}" for v in styles.QUEST_AREAS) + ";}")
    if s["colors"]:
        # Nonzero alpha distinguishes a deliberate black override from an absent one.
        data = [0]*176
        for key, value in s["colors"].items():
            data[int(key)] = 0xff000000 | int(value[1:], 16)
        rows = ["uint4(" + ",".join(str(v)+"u" for v in data[i:i+4]) + ")" for i in range(0, 176, 4)]
        lines += ["static const uint4 overrides[44]={" + ",".join(rows) + "};",
                  "uint customColor(uint id){return overrides[id>>2][id&3];}"]
    else:
        lines.append("uint customColor(uint id){return 0;}")
    return "\n".join(lines) + "\n"


def compile_style(style, *, active=None):
    names = styles.validate(style)
    atlas = typeface.atlas(names, style, style["mode"], active=active)
    return _compile(style["mode"], settings(style), atlas)


def _source(mode, header, atlas):
    generated = {"settings.hlsli": header, "atlas.hlsli": atlas}

    def expand(name, stack):
        if name in stack or name not in SHADER_FILES and name not in generated:
            raise ValueError(f"未知或循环引用的显示资源 {name}")
        if name in generated:
            source = generated[name]
        else:
            source = SHADER_FILES[name].read_text(encoding="utf-8-sig")
        return _INCLUDE.sub(lambda m: expand(m[1], stack + (name,)), source)

    return "#define NAV_STYLE " + ("2" if mode == "edge" else "1") + "\n" + expand("overlay.hlsl", ())


@lru_cache(maxsize=24)
def _compile(mode, header, atlas):
    return d3dcompile.compile_resolve(_source(mode, header, atlas))
