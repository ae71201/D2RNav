"""Build the shared navigation kernel and optional Edge layout."""
import json
from pathlib import Path

from scripts.wayfinder.core import build


def compile_compute(kind: str, out: Path, cache: Path, selection=None) -> bytes:
    if kind not in ("panel", "edge"):
        raise ValueError(f"Unknown compute profile: {kind!r}")
    wf = build.SOURCE.parent
    hd = cache / "WayfinderHD13"
    defines = ["NAV_DIRECT=1"]
    if kind == "edge":
        from scripts.wayfinder.core.captions import labels
        from tools.display.adaptive import edge_sizes
        defines.append("NAV_EDGE_CACHE=1")
        out.mkdir(exist_ok=True, parents=True)
        (out / "widths.hlsli").write_text(
            edge_sizes(labels(), {"font": "yahei", "fontSize": 21}), encoding="ascii")
    kernel = build.compile_kernel(
        out, hd=hd, defines=defines, includes=(wf / "render", wf / "render/edge", wf), selection=selection
    )
    # compile_kernel pins this manifest. Check the enclosing SHAD header too.
    name = "data/hd/shaders/cs_light_bin_c.bin"
    manifest = json.loads((hd / "manifest.json").read_bytes())
    stock = build.checked(hd / "mods/WayfinderHD13/WayfinderHD13.mpq" / name, manifest[name])
    return build.replace_kernel(stock, kernel.read_bytes())
