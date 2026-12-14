"""Compile the three Resolve layouts directly from their shared HLSL sources."""

import json
import struct
import subprocess
from pathlib import Path

from scripts.wayfinder.catalog import RESERVED
from scripts.wayfinder.compat.pso.check import Package, u32
from scripts.wayfinder.core.build import SDK, SOURCE, replace_permutation
from scripts.wayfinder.particle.typeface import atlas

WF = SOURCE.parent
RENDER = WF / "render"
RESOLVE = "ps_transparent_resolve.bin"
STOCK_DXBC = "37c94a4e28eae010f720e258267f9035b8b9fcfe83c3ffa5486eadddfac4364c"
PANEL = ("NAV_STYLE=1",)
DEFINES = {
    "head": PANEL,
    "feet": (*PANEL, "NAV_PANEL_FEET=1"),
    "edge": ("NAV_STYLE=2",),
}


def compile_graphics(mode: str, out: Path, cache: Path) -> bytes:
    """Compile one layout, preserving the stock pass and its permutation header."""
    if mode not in DEFINES:
        raise ValueError(f"Unknown Resolve layout: {mode}")
    stock = Package(cache / "WayfinderHD13" / RESOLVE)
    if stock.count != 1 or struct.unpack("<5Q", stock[0].binding) != (0, 0x3C00, 0, 1, 0):
        raise ValueError("Unexpected native Resolve bindings")

    # Label IDs must agree with the core. Each word stores up to four glyph IDs.
    names = json.loads((RENDER / "labels.json").read_bytes())
    if (len(names) != 173 or any(names[i] for i in RESERVED)
            or any(not isinstance(name, str) or len(name) > 4 for name in names)):
        raise ValueError("Invalid Resolve label table")
    out.mkdir(parents=True, exist_ok=True)
    (out / "atlas.hlsli").write_text(atlas(names=names, native23=mode == "edge"), encoding="ascii")
    binary = out / "resolve.cso"
    # Treat warnings as errors here. FXC's /WX also changes the DXBC flags.
    compiled = subprocess.run(
        [SDK / "fxc.exe", "/nologo", "/O3", "/T", "ps_5_0", "/E", "main",
         *(f"/D{d}" for d in DEFINES[mode]),
         "/I", out, "/I", WF, "/I", SOURCE, "/I", RENDER / "edge",
         "/Fo", binary, "/Fc", out / "resolve.asm", RENDER / "resolve.hlsl"],
        cwd=out, capture_output=True,
    )
    if compiled.returncode or compiled.stderr.strip():
        raise RuntimeError((compiled.stderr + compiled.stdout).decode(errors="replace"))

    code = binary.read_bytes()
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
