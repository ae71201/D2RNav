"""Offline D3D12 PSO creation only, one hardware adapter per model/driver by default."""

import argparse
from collections import Counter
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import statistics
import struct
import subprocess
import sys

SRC = Path(__file__).resolve().parent
ART = SRC.parents[3] / "artifacts"
HD = ART / "WayfinderHD13"
SPLIT = ART / "WayfinderSplit"
OUT = ART / "WayfinderCompat/pso"
EXE = OUT / "probe.exe"
MODS = Path("C:/Diablo II Resurrected/mods")


def u32(buffer, offset):
    return struct.unpack_from("<I", buffer, offset)[0]


@dataclass
class Shader:
    binding: bytes
    code: bytes

    def metadata(self):
        code = self.code
        if code[:4] != b"DXBC" or u32(code, 24) != len(code):
            raise ValueError("Invalid DXBC/DXIL container")
        chunks = {}
        for i in range(u32(code, 28)):
            k = u32(code, 32 + i * 4)
            length = u32(code, k+4)
            if k + 8 + length > len(code):
                raise ValueError("Truncated shader chunk")
            chunks[code[k:k+4]] = k+8
        flags = struct.unpack_from("<Q", code, chunks[b"SFI0"])[0] if b"SFI0" in chunks else None
        fmt = next(tag for tag in (b"DXIL", b"SHEX", b"SHDR") if tag in chunks)
        version = u32(code, chunks[fmt])
        return dict(sha256=hashlib.sha256(code).hexdigest(), size=len(code), format=fmt.decode(),
                    shader_model=f"{version>>4 & 15}.{version & 15}", sfi0=hex(flags) if flags is not None else None,
                    # No SFI0 is distinct from a zero mask, particularly for stripped DXBC.
                    requires=None if flags is None else [name for mask, name in (
                        (1, "FP64"), (0x20, "FP64_EXT"), (0x8000, "INT64")) if flags & mask])

    def serialize(self):
        return self.binding + struct.pack("<I", len(self.code)) + self.code


class Package:
    def __init__(self, path):
        self.raw = path.read_bytes()
        self.prm = self.raw.index(b"PRM[PRM[")
        self.base = self.prm + u32(self.raw, self.prm+20)
        self.count = u32(self.raw, self.prm+8)

    def __getitem__(self, i):
        if not 0 <= i < self.count:
            raise IndexError(i)
        start = self.base + u32(self.raw, self.prm + 28 + 4*i)
        end = start + u32(self.raw, start+24)
        if end > len(self.raw) or end < start+124:
            raise ValueError(f"Invalid SHAD entry {i}")
        return Shader(self.raw[start+44:start+84], self.raw[start+92:end])


def inventory():
    rows = subprocess.check_output([EXE], encoding="utf-8", timeout=30).splitlines()
    result = []
    for row in rows:
        n, name, vendor, dev, driver, fp64, int64, sm = row.split("\t")
        result.append(dict(index=int(n), name=name, vendor=hex(int(vendor)), device=hex(int(dev)),
                           driver=driver, fp64=fp64 == "1", int64=None if int64 == "-1" else int64 == "1",
                           shader_model=".".join(sm) if sm != "0" else None))
    return result


def run(index, entries, repeat):
    data = bytearray(struct.pack("<I", len(entries)))
    for shaders in entries:
        data.extend(struct.pack("<I", repeat if len(shaders) == 1 else 0))
        for shader in shaders:
            data.extend(shader.serialize())
    output = subprocess.check_output([EXE, str(index)], input=data, timeout=360).decode("utf-8")
    rows = []
    for line in output.splitlines():
        status, ms = line.split("\t")
        rows.append(dict(hr=status, ms=float(ms)))
    if len(rows) != sum(repeat if len(s) == 1 else 1 for s in entries):
        raise RuntimeError("incomplete PSO output")
    return rows


def cs_entries(paths, mods):
    binding = Package(HD / "pipeline/cs_light_bin_c.bin")[0].binding
    if not paths:
        for mod in ("WayfinderHD13", "D2PathMaster"):
            base = mods / mod / (mod+".mpq") / "data/hd/shaders"
            for fn in ("cs_light_grid_c", "cs_light_bin_c"):
                shader = Package(base / (fn+".bin"))[0]
                if fn == "cs_light_bin_c":
                    ref = HD / "combined.dxil" if mod == "WayfinderHD13" else ART / "PathMaster200Review/bin.cso"
                    if shader.code != ref.read_bytes():
                        raise ValueError(f"Installed {mod} has changed: mismatch with {ref}")
                yield mod+"/"+fn, shader
    for path in paths:
        data = path.read_bytes()
        # For standalone final DXIL, reuse only HD13's original descriptor masks.
        yield str(path), Shader(binding, data) if data.startswith(b"DXBC") else Package(path)[0]


def compute(indices, args):
    entries = list(cs_entries(args.paths, args.mods))
    report = {name: dict(shader.metadata(), adapters={i: {"samples": []} for i in indices})
              for name, shader in entries}
    rounds, repeats = (args.repeats, 1) if args.round_robin else (1, args.repeats)
    for turn in range(rounds):
        offset = turn % len(entries)
        for name, shader in entries[offset:] + entries[:offset]:
            for idx in indices:
                rows = run(idx, [(shader,)], repeats)
                report[name]["adapters"][idx]["samples"].extend(rows)
                print(name, idx, report[name]["sfi0"], rows, flush=True)
    for record in report.values():
        for adapter in record["adapters"].values():
            rows = adapter["samples"]
            adapter["median_ms"] = (statistics.median(r["ms"] for r in rows)
                                    if all(r["hr"] == "0x00000000" for r in rows) else None)
    return report


def graphics_jobs():
    # Use the same VS/PS pairs already validated in the HD13 D3D12 fixture.
    pairs = [tuple(map(int, line.split()[:2])) for line in
             (HD / "pipeline/graphics.txt").read_text().splitlines() if re.match(r"^\d+ \d+ ", line)]
    modified = {i for i in range(3456,4032) if i % 24 >= 12}
    if len(pairs) != 309 or not modified <= {p for p, _ in pairs}:
        raise ValueError("Incomplete billboard fixture")
    vs = Package(HD / "vs_popcorn_uber_billboard_v.bin")
    folder = SPLIT / "hd/shaders"
    billboard = "ps_popcorn_uber_billboard_p.bin"
    for label, path in (("particle", SPLIT / "particle"), ("hd", folder)):
        ps = Package(path / billboard)
        yield label + "_billboard", [(p, v, vs[v], ps[p]) for p,v in pairs]
    for name, inputs in (("compose", HD), ("transparent_resolve", folder)):
        vs = Package(inputs / ("vs_" + name + "_v.bin" if name == "compose" else "vs_" + name + ".bin"))
        ps = Package(folder / ("ps_" + name + "_p.bin" if name == "compose" else "ps_" + name + ".bin"))
        yield "hd_" + name, [(i, 0, vs[0], ps[i]) for i in range(ps.count)]


def graphics(indices):
    report = {}
    for name, cases in graphics_jobs():
        rows = [dict(ps=p, vs=v, vertex=vertex.metadata(), pixel=pixel.metadata()) for p,v,vertex,pixel in cases]
        report[name] = dict(cases=rows, adapters={})
        for idx in indices:
            results = run(idx, [(a,b) for _,_,a,b in cases], 1)
            stats = Counter(r["hr"] for r in results)
            report[name]["adapters"][idx] = dict(counts=stats, results=results)
            print(name, idx, dict(stats), flush=True)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="*", type=Path, help="Final HD-layout DXIL or a single compute SHAD package")
    parser.add_argument("--graphics", action="store_true", help="Test both split graphics products instead of compute")
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--round-robin", action="store_true", help="Rotate shader order and recreate the process/device for each sample")
    parser.add_argument("--mods", type=Path, default=MODS)
    parser.add_argument("--adapter", type=int, action="append", help="DXGI adapter index, repeatable")
    parser.add_argument("--rebuild", action="store_true")
    parser.add_argument("--name", help="Output report basename")
    args = parser.parse_args()
    if not 1 <= args.repeats <= 30 or (args.graphics and args.paths):
        parser.error("Use 1..30 repeats and only specify paths in compute mode")
    name = args.name or ("graphics" if args.graphics else "candidates" if args.paths else "installed")
    if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
        parser.error("Expected a simple output name")
    OUT.mkdir(exist_ok=True, parents=True)
    if args.rebuild or not EXE.exists() or any(p.stat().st_mtime_ns > EXE.stat().st_mtime_ns for p in SRC.glob("*.*") if p.suffix in (".cmd",".cpp")):
        subprocess.run(["cmd", "/c", str(SRC / "build.cmd")], cwd=OUT, check=True)
    devices = inventory()
    by_type = {}
    for device in devices:
        key = device["vendor"], device["device"], device["driver"]
        by_type.setdefault(key, device["index"])
    indices = args.adapter or list(by_type.values())
    if not indices or set(indices) - {d["index"] for d in devices}:
        parser.error("No matching hardware adapters")
    result = dict(inventory=devices, tested=indices, units="ms", explicit_cached_pso=False,
                  round_robin=args.round_robin)
    if args.graphics:
        result["graphics"] = graphics(indices)
        failed = any(a["counts"].get("0x00000000", 0) != len(g["cases"])
                     for g in result["graphics"].values() for a in g["adapters"].values())
    else:
        result["compute"] = compute(indices, args)
        failed = any(a["median_ms"] is None for c in result["compute"].values() for a in c["adapters"].values())
    path = OUT / (name+".json")
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(path, flush=True)
    # Report the failed reference case too. Exit code 1 is expected for HD13 on the UHD 770.
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
