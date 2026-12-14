"""Create D3D12 pipelines from the actual release ZIPs, without launching D2R."""

from pathlib import Path
from zipfile import Path as ZipPath
from zipfile import ZipFile

from nav import CS, MODES, PS, prefix
from scripts.wayfinder.compat.pso import check


def _shader(path):
    package = check.Package(path)
    if package.count != 1:
        raise ValueError(f"Expected one shader permutation in {path}")
    return package[0]


def check_gpu(folder: Path, cache: Path, modes=tuple(MODES)) -> None:
    """Check both compute passes and the native VS + Resolve PS on each adapter model."""
    vertex = _shader(cache / "WayfinderHD13/vs_transparent_resolve.bin")
    jobs = {}
    for mode in modes:
        name = MODES[mode]
        with ZipFile(folder / f"{name}.zip") as archive:
            base = ZipPath(archive, prefix(mode))
            jobs[f"{name} grid"] = (_shader(base / "data/hd/shaders/cs_light_grid_c.bin"),)
            jobs[f"{name} bin"] = (_shader(base / CS),)
            jobs[f"{name} resolve"] = (vertex, _shader(base / PS))
    if not jobs:
        raise ValueError("No modes selected for GPU validation")

    old_exe = check.EXE
    check.EXE = cache / "WayfinderCompat/pso/probe.exe"
    try:
        seen = set()
        for device in check.inventory():
            key = (device["vendor"], device["device"], device["driver"])
            if key in seen:
                continue
            seen.add(key)
            rows = check.run(device["index"], list(jobs.values()), 1)
            for label, row in zip(jobs, rows, strict=True):
                if row["hr"] != "0x00000000":
                    raise RuntimeError(f"{device['name']} {label}: {row['hr']}")
            print(f"{device['name']} ({device['driver']}): {len(rows)} D3D12 PSOs OK")
        if not seen:
            raise RuntimeError("No D3D12 hardware adapters available")
    finally:
        check.EXE = old_exe
