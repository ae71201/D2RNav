"""Check release PSOs and replay the two packed bin kernels on D3D12 hardware."""

from collections import Counter
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
from tempfile import TemporaryDirectory
from zipfile import Path as ZipPath
from zipfile import ZipFile

from nav import CS, MODES, PS, prefix
from test_edge_layout import check_layout
from scripts.wayfinder.compat.pso import check


HERE = Path(__file__).resolve().parent
ROOMS = (50, 51, 61, 74, 90, 91, *range(93, 100), 114, 116, *range(119, 128))
FRAME = struct.Struct("<1028I")  # Four light counts and four complete bins.


def _compile(work):
    """Use the local SDK, without installing anything or distributing binaries."""
    if shutil.which("cl") and os.getenv("INCLUDE"):
        setup = ""
    else:
        vs = Path(os.environ["ProgramFiles(x86)"]) / "Microsoft Visual Studio/Installer/vswhere.exe"
        path = subprocess.check_output([
            vs, "-latest", "-products", "*", "-requires", "Microsoft.VisualStudio.Component.VC.Tools.x86.x64",
            "-property", "installationPath", "-utf8",
        ], encoding="utf8").strip()
        if not path:
            raise RuntimeError("--gpu needs MSVC x64 and the Windows SDK")
        setup = f'call "{path}\\VC\\Auxiliary\\Build\\vcvars64.bat" >nul || exit /b 1\n'
    (work / "build.cmd").write_text(
        "@echo off\n" + setup
        + 'cl /nologo /utf-8 /O2 /EHsc /std:c++20 "%NAV_SOURCE%" /Fe:nav_replay.exe /link d3d12.lib dxgi.lib\n',
        encoding="mbcs",
    )
    env = dict(os.environ, NAV_SOURCE=str(HERE / "nav_replay.cpp"), TMP=str(work), TEMP=str(work))
    subprocess.run(["cmd", "/d", "/c", "build.cmd"], cwd=work, env=env, check=True)
    return work / "nav_replay.exe"


def _shader(path):
    package = check.Package(path)
    if package.count != 1:
        raise ValueError(f"Expected one shader permutation in {path}")
    return package[0]


def _cases():
    """Frozen working captures. Each area is [x, y, w, h, *[ID, local x, local y]]."""
    fixtures = json.loads((HERE / "nav_replay_cases.json").read_bytes())
    if not fixtures:
        raise ValueError("Missing navigation fixtures")
    for data in fixtures:
        seed = data["seed"]
        areas = data["areas"]

        def frame(level, eye, lamps, reset=False):
            raw = struct.pack("<II3f", reset, len(lamps), *eye)
            raw += b"".join(struct.pack("<3f", *light) for light in lamps)
            return seed, level, areas.get(str(level)), raw

        # A real camp grid recovers the seed. Dots are empty tiles. Hex digits
        # are the twelve radius codes in 10-world-unit steps along X and Z.
        x, z = data["anchor"]
        u, v = data["floor_origin"]
        lights = [(x, z, 48.625)]
        for j, row in enumerate(data["floor"]):
            lights.extend((u + 10*i, v + 10*j, 288.625 + int(code, 16))
                          for i, code in enumerate(row) if code != ".")
        yield frame(1, (x + .96, z + .96, 441.97), lights, True)

        # Every directed transition between these stations, followed by a
        # second frame at the same location. Keep the bin state throughout.
        stations = {35: data["station35"], 52: (10104, 6698), 74: (25449, 5449)}
        for level in (35, 52, 74, 35, 74, 52, 35):
            x, z = (2*p for p in stations[level])
            lamps = [(x + 3, z - 2, 25), (x, z, 305.625 if level == 35 else 306.625)]
            for _ in range(2):
                yield frame(level, (x + 1, z + 1, 441.94), lamps)

        # Begin each path at a real station. Walk within the room, then take
        # a door without injecting a town beacon at the destination.
        seen = set(stations)
        for path in data["paths"]:
            for j, (level, u, v) in enumerate(path):
                seen.add(level)
                if j and path[j-1][0] == level:
                    _, a, b = path[j-1]
                    steps = (max(abs(u-a), abs(v-b))+39)//40
                    for k in range(1, steps):
                        px, py = a+(u-a)*k//steps, b+(v-b)*k//steps
                        yield frame(level, (2*px+1, 2*py+1, 441.94), [(2*px, 2*py, 25)])
                lamps = [(2*u, 2*v, 25)]
                if not j:
                    lamps.append((2*u, 2*v, 304.625 + _act(level)))
                yield frame(level, (2*u+1, 2*v+1, 441.94), lamps)
        if any(lv not in seen or str(lv) not in areas for lv in (*ROOMS, 20, 21)):
            raise ValueError("incomplete preset/door coverage")


def _act(level):
    return sum(level >= town for town in (1, 40, 75, 103, 109))


def _validate(words, seed, level, expected, edge):
    def packed(x, y):
        return x | (y << 16)

    def used(n):
        return (n & 63) + ((n >> 6) & 1023) + ((n >> 16) & 255) + (n >> 24)

    counts, b = words[:4], words[4:]
    act = _act(level)
    if b[217] != seed or b[218] != (~seed & 0xffffffff):
        raise ValueError(f"seed mismatch, got {b[217]}")
    if b[219] != act or b[239] != level or b[236] != 0x57460103 or not (b[225] & 0xff00):
        raise ValueError(f"unexpected act/level/status: {b[219]}/{b[239]}/{b[236]:#x}")
    if expected is None:  # Intermediate approach, no frozen pin array.
        return
    x, y, w, h, *pins = expected
    flags = act | (((1 << len(pins))-1) << 8)
    ids = sum(label << (8*i) for i, (label, _, _) in enumerate(pins))
    points = tuple(packed(u, v) for _, u, v in pins) + (0,) * (8-len(pins))
    if b[239:242] != (level, packed(x, y), packed(w, h)):
        raise ValueError(f"area or geometry mismatch, got {b[239:242]}")
    if (b[236] != 0x57460103 or b[225] != flags or b[244:252] != points
            or b[252] | (b[253] << 32) != ids):
        raise ValueError(f"navigation targets differ, status {b[236]:#x}, flags {b[225]:#x}, IDs {b[252:254]}")
    if not edge:
        return

    # Validate the current layout, not a previous frame's seed replica.
    slot = next((i for i in (1, 2, 3) if used(counts[i]) <= 168), None)
    if slot is None:
        raise ValueError("no eligible layout bin")
    layout = b[256*slot:256*(slot+1)]
    if layout[249] != packed(1920, 1080) or layout[251] != 0x4D553601:
        raise ValueError("missing Edge layout")
    if Counter(layout[193 + 7*j] & 255 for j in range(len(pins))) != Counter(t[0] for t in pins):
        raise ValueError("Edge layout IDs differ")
    check_layout(layout, len(pins))
    for j in range(len(pins)):
        for mask in (layout[168:184], layout[184:193]):
            if not any(word & (0x01010101 << j) for word in mask):
                raise ValueError(f"empty Edge grid mask for record {j}")


def _replay(device, kind, shader, cases):
    if struct.unpack("<5Q", shader.binding) != (3, 0x120, 0, 0, 0x1008):
        raise ValueError(f"Unexpected {kind} light bin SHAD bindings")
    payload = shader.serialize() + struct.pack("<I", len(cases)) + b"".join(c[-1] for c in cases)
    output = subprocess.check_output([check.EXE, "--replay", str(device["index"])], input=payload, timeout=360)
    if len(output) != len(cases) * FRAME.size:
        raise RuntimeError(f"{kind} returned an incomplete replay")
    for i, (words, (seed, level, expected, _)) in enumerate(zip(FRAME.iter_unpack(output), cases, strict=True)):
        try:
            _validate(words, seed, level, expected, kind == "edge")
        except ValueError as exc:
            raise RuntimeError(f"{device['name']} {kind} frame {i}, seed {seed}, area {level}: {exc}") from exc


def check_gpu(folder: Path, cache: Path, modes=tuple(MODES)) -> None:
    """Check grid/Resolve PSOs and execute each distinct bin PSO exactly once per suite."""
    vertex = _shader(cache / "WayfinderHD13/vs_transparent_resolve.bin")
    jobs, kernels = {}, {}
    for mode in modes:
        name = MODES[mode]
        with ZipFile(folder / f"{name}.zip") as archive:
            base = ZipPath(archive, prefix(mode))
            jobs[f"{name} grid"] = (_shader(base / "data/hd/shaders/cs_light_grid_c.bin"),)
            jobs[f"{name} resolve"] = (vertex, _shader(base / PS))
            kind = "edge" if mode == "edge" else "panel"
            shader = _shader(base / CS)
            if kernels.setdefault(kind, shader) != shader:
                raise ValueError("Head and Feet must share a compute shader")
    if not jobs:
        raise ValueError("No modes selected for GPU validation")

    cases = list(_cases())
    with TemporaryDirectory(prefix="nav-gpu-") as tmp:
        old_exe = check.EXE
        check.EXE = _compile(Path(tmp))
        try:
            seen = set()
            for device in check.inventory():
                key = (device["vendor"], device["device"], device["driver"])
                if key in seen:
                    continue
                seen.add(key)
                results = check.run(device["index"], list(jobs.values()), 1)
                for label, row in zip(jobs, results, strict=True):
                    if row["hr"] != "0x00000000":
                        raise RuntimeError(f"{device['name']} {label}: {row['hr']}")
                for kind, shader in kernels.items():
                    _replay(device, kind, shader, cases)
                print(f"{device['name']} ({device['driver']}): {len(jobs)+len(kernels)} D3D12 PSOs OK, "
                      f"{len(cases)} frames per kernel, {len(ROOMS)} preset areas and 35/52/74 transitions OK")
            if not seen:
                raise RuntimeError("No D3D12 hardware adapters available")
        finally:
            check.EXE = old_exe
