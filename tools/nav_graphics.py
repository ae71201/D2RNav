"""Compile the three Resolve layouts directly from their shared HLSL sources."""

import re
import struct
import subprocess
from pathlib import Path

from scripts.wayfinder.core.navigation import WAYPOINT, labels
from scripts.wayfinder.compat.pso.check import Package, u32
from scripts.wayfinder.core.build import SDK, SOURCE, replace_permutation
from tools.display import adaptive

WF = SOURCE.parent
RENDER = WF / "render"
DISPLAY = Path(__file__).resolve().parent / "display"
RESOLVE = "ps_transparent_resolve.bin"
STOCK_DXBC = "37c94a4e28eae010f720e258267f9035b8b9fcfe83c3ffa5486eadddfac4364c"
PANEL = ("NAV_STYLE=1",)
DEFINES = {
    "head": PANEL,
    "feet": (*PANEL, "NAV_PANEL_FEET=1"),
    "edge": ("NAV_STYLE=2",),
}


def compile_graphics(mode: str, out: Path, cache: Path, locale=None) -> bytes:
    """Compile one layout, preserving the stock pass and its permutation header."""
    if mode not in DEFINES:
        raise ValueError(f"Unknown Resolve layout: {mode}")
    stock = Package(cache / "WayfinderHD13" / RESOLVE)
    if stock.count != 1 or struct.unpack("<5Q", stock[0].binding) != (0, 0x3C00, 0, 1, 0):
        raise ValueError("Unexpected native Resolve bindings")

    # Keep the release's own panel and edge positioning. Share only the
    # proportional caption atlas and its SM5 sampler with the style builder.
    names = labels(locale)
    korean = re.search("[가-힣ㄱ-ㅎㅏ-ㅣ]", "".join(names))
    style = {"font": "malgun" if korean else "yahei", "fontSize": 21 if mode == "edge" else 19}
    atlas = adaptive.atlas(names, style, mode)
    out.mkdir(parents=True, exist_ok=True)
    if mode == "edge":
        (out / "widths.hlsli").write_text(adaptive.edge_sizes(names, style), encoding="ascii")
    (out / "atlas.hlsli").write_text(
        f"static const uint WAYPOINT_ID={WAYPOINT};\n" + atlas,
        encoding="ascii")
    binary = out / "resolve.cso"
    # Treat warnings as errors here. FXC's /WX also changes the DXBC flags.
    compiled = subprocess.run(
        [SDK / "fxc.exe", "/nologo", "/O3", "/T", "ps_5_0", "/E", "main",
         *(f"/D{d}" for d in DEFINES[mode]),
         *(["/DNAV_CUSTOM_WIDTHS=1"] if mode == "edge" and names != labels() else []),
         "/I", out, "/I", WF, "/I", SOURCE, "/I", RENDER / "edge", "/I", DISPLAY,
         "/Fo", binary, "/Fc", out / "resolve.asm", RENDER / "resolve.hlsl"],
        cwd=out, capture_output=True,
    )
    if compiled.returncode or compiled.stderr.strip():
        raise RuntimeError((compiled.stderr + compiled.stdout).decode(errors="replace"))

    return package_pixel(stock, binary.read_bytes(), out, mode)


def package_pixel(stock, code, out, mode):
    """Wrap native SDK output with the original pass and release bindings."""
    data = bytearray(replace_permutation(stock.raw, code, STOCK_DXBC))
    # Retain the four scene textures and sampler, adding t4/t5 and camera b3.
    header = stock.base + u32(stock.raw, stock.prm + 28)
    binding = struct.pack("<5Q", 0, 0x3C30, 0, 1, 8)
    data[header + 44:header + 84] = binding
    path = out / RESOLVE
    path.write_bytes(data)
    result = Package(path)[0]
    if result.code != code or result.binding != binding:
        raise ValueError(f"Invalid {mode} Resolve package")
    return bytes(data)
