"""Check D3D12 pipeline creation using the two verified, packaged releases."""

import argparse
from collections import Counter
import json
from pathlib import Path
import re
from statistics import median
import subprocess
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from scripts.wayfinder.compat.pso import check
from scripts.wayfinder.core.build import digest
from scripts.wayfinder.core.verify import require
from scripts.wayfinder.dual import package


OUT = package.OUT / "pso"
SUCCESS = "0x00000000"
REPEATS = 3


def released_shaders(delivery):
    """Read from mods only. Package verification binds these files to both ZIPs."""
    stages = {}
    hashes = {}
    for name in package.VARIANTS:
        root = package.OUT / "mods" / name / (name + ".mpq")
        manifest = package.read_json(package.OUT / "manifests" / (name + ".json"))
        stages[name], hashes[name] = {}, {}
        for key, sha in manifest.items():
            if not key.startswith(package.SHADER):
                continue
            stage = check.Package(root / key)
            require(digest(stage.raw) == sha, f"Changed shader {name}/{key}")
            stages[name][Path(key).name] = stage
            hashes[name][key] = sha

    compute = {}
    for key in (package.BIN, package.GRID):
        filename = Path(key).name
        a, b = (stages[name][filename] for name in package.VARIANTS)
        require(a.count == 1 and a.raw == b.raw
                and digest(a.raw) == delivery["core"]["compute"][key], f"Different {filename}")
        compute[filename] = a[0]
    kernel = compute[Path(package.BIN).name].metadata()
    require(kernel["sha256"] == delivery["core"]["shader"] and kernel["sfi0"] == "0x0",
            "Unexpected release kernel")
    return stages, hashes, compute


def graphics_jobs(stages):
    # The two stock vertex shaders and the VS/PS pairing list are the only
    # external graphics inputs. All modified stages come from the final mods.
    lines = (check.HD / "pipeline/graphics.txt").read_text().splitlines()
    pairs = [tuple(map(int, row.split()[:2])) for row in lines if re.match(r"^\d+ \d+ ", row)]
    modified = {i for i in range(3456, 4032) if i % 24 >= 12}
    require(len(pairs) == len(set(pairs)) == 309 and modified <= {p for p, _ in pairs},
            "Incomplete HD13 billboard pair list")
    vertex = check.Package(check.HD / "vs_popcorn_uber_billboard_v.bin")
    for name in package.VARIANTS:
        pixel = stages[name][package.BILL]
        yield name + "/billboard", [(p, v, vertex[v], pixel[p]) for p, v in pairs]
    hd = stages[package.HD]
    compose = check.Package(check.HD / "vs_compose_v.bin")[0]
    yield package.HD + "/compose", [(p, 0, compose, hd["ps_compose_p.bin"][p]) for p in range(6)]
    yield package.HD + "/resolve", [(0, 0, hd["vs_transparent_resolve.bin"][0],
                                     hd["ps_transparent_resolve.bin"][0])]


def probe_devices(rebuild):
    OUT.mkdir(parents=True, exist_ok=True)
    check.EXE = OUT / "probe.exe"
    if rebuild or not check.EXE.exists() or any(
        (check.SRC / name).stat().st_mtime_ns > check.EXE.stat().st_mtime_ns
        for name in ("build.cmd", "probe.cpp")
    ):
        subprocess.run(["cmd", "/c", str(check.SRC / "build.cmd")], cwd=OUT, check=True)
    inventory = check.inventory()
    # DXGI can expose the same device at several indices.
    devices = {}
    for device in inventory:
        devices.setdefault(device["vendor"], device["index"])
    require({"0x10de", "0x8086"} <= devices.keys(), "Both NVIDIA and Intel hardware are required")
    return inventory, [devices["0x10de"], devices["0x8086"]]


def measure(indices, stages, compute):
    cs, graphics = {}, {}
    for key, shader in compute.items():
        cs[key] = dict(shader.metadata(), adapters={})
        for idx in indices:
            samples = check.run(idx, [(shader,)], REPEATS)
            passed = all(row["hr"] == SUCCESS for row in samples)
            ms = median(row["ms"] for row in samples) if passed else None
            cs[key]["adapters"][idx] = dict(samples=samples, median_ms=ms)
            print(key, idx, samples, flush=True)
    for key, jobs in graphics_jobs(stages):
        cases = [dict(ps=p, vs=v, vertex=vs.metadata(), pixel=ps.metadata())
                 for p, v, vs, ps in jobs]
        graphics[key] = dict(cases=cases, adapters={})
        for idx in indices:
            results = check.run(idx, [(vs, ps) for _, _, vs, ps in jobs], 1)
            counts = Counter(row["hr"] for row in results)
            graphics[key]["adapters"][idx] = dict(counts=counts, results=results)
            print(key, idx, dict(counts), flush=True)
    summary = {}
    for idx in indices:
        good_cs = sum(s["adapters"][idx]["median_ms"] is not None for s in cs.values())
        good_graphics = sum(g["adapters"][idx]["counts"][SUCCESS] for g in graphics.values())
        summary[idx] = dict(graphics_passed=good_graphics, compute_passed=good_cs,
                            passed=good_graphics == 625 and good_cs == 2)
    return dict(summary=summary, compute=cs, graphics=graphics)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rebuild", action="store_true", help="Rebuild the D3D12 probe")
    args = parser.parse_args()
    subprocess.run([sys.executable, "-B", "-X", "utf8", package.__file__, "--check"], check=True)
    delivery = package.read_json(package.OUT / "manifests/delivery.json")
    stages, hashes, compute = released_shaders(delivery)
    devices, indices = probe_devices(args.rebuild)
    result = dict(delivery=delivery, shader_files=hashes, inventory=devices, tested=indices,
                  units="ms", explicit_cached_pso=False, **measure(indices, stages, compute))
    for name in package.VARIANTS:
        archive = package.OUT / (name + "-Hell.zip")
        require(digest(archive.read_bytes()) == delivery[name]["sha256"], f"ZIP changed: {name}")
    report = OUT / "report.json"
    report.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(report, result["summary"], flush=True)
    require(all(row["passed"] for row in result["summary"].values()), "Release PSO creation failed")


if __name__ == "__main__":
    main()
