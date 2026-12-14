"""Isolated HD13 feature ablation. Never edit the active kernel or installed mods."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parent / "core"))
import build as tools

HD = tools.HD
OUT = ROOT / "artifacts/WayfinderCompat"
VARIANTS = ("original", "precomputed", "portable")

from basis import generate_tables, plane


def transform(text, kind, *, metadata=None):
    table, rows = generate_tables(text if metadata is None else metadata)
    table = table.split("uint basisIndex(")[0]
    header = (HERE / "inversion.hlsli").read_text(encoding="utf-8")
    if kind == "precomputed":
        header = "#define NATIVE_WIDE 1\n" + header
    i = text.index("static const uint64_t marshMod")
    end = text.index("static const uint matrixWords" if metadata is None else "static int gridDelta", i)
    text = text[:i] + table + header + "\n" + text[end:]
    start = text.index("uint roomSeed(")
    stop = text.index("float coeffAt(", start)
    block = text[start:stop]
    if block.count("uint64_t s=pack64(") != 4 or block.count("uint(s)") != 7:
        raise ValueError("Unexpected room RNG expressions")
    block = block.replace("uint64_t s=pack64(", "uint2 s=uint2(").replace("uint(s)", "s.x")
    i = block.index("    Plane p=planeAt(")
    end = block.index("        g-=", i)
    block = block[:i] + """    Plane p=planeAt(k,(root-666u)*0x8a3e6e0du);
    [loop]for(uint a=0;a<p.width;a++){
        uint2 xx=p.firstX,yy=p.firstY;
        p.firstX=wideAdd(p.firstX,p.colX);
        p.firstY=wideAdd(p.firstY,p.colY);
        [loop]for(uint b=0;b<p.height;b++){
        bool fits=(xx.y|yy.y)==0 && yy.x<marshMul;
        uint g=(xx.x-667u)*0x8a3e6e0du;
        xx=wideAdd(xx,p.rowX);
        yy=wideAdd(yy,p.rowY);
        if(!fits)continue;
""" + block[end:]
    close = block.index("\n    }", block.index("InterlockedMin(chosen"))
    block = block[:close] + "\n        }" + block[close:]
    return text[:start]+block+text[stop:], rows


def inspect(path, threads="8,4,16"):
    data = path.read_bytes()
    blob = subprocess.check_output([tools.SDK/"dxc.exe", "-dumpbin", path]).decode()
    if f"NumThreads=({threads})" not in blob:
        raise ValueError("HD13 dispatch geometry changed")
    chunks = {}
    for off in struct.unpack_from("<%dI" % struct.unpack_from("<I",data,28)[0],data,32):
        tag, length = struct.unpack_from("<4sI",data,off)
        chunks[tag] = data[off+8:off+8+length]
    flags, = struct.unpack("<Q", chunks[b"SFI0"])
    arithmetic = re.findall(r"^  .*?\b(?:add|sub|mul|udiv|sdiv|shl|ashr|lshr|urem|srem)\b[^\n]*?\bi64\b",blob,re.M)
    return dict(sha256=hashlib.sha256(data).hexdigest(), bytes=len(data), sfi0=hex(flags),
                doubles=bool(flags & 1), double_extensions=bool(flags & 0x20),
                int64=bool(flags & 0x8000), integer64_math=len(arithmetic),
                fp64_instructions=len(re.findall(r"^  [^\n]*\bdouble\b",blob,re.M)))


def compile_variant(kind):
    folder = OUT/kind
    folder.mkdir(parents=True,exist_ok=True)
    source = (HD/"nav.hlsl").read_text()
    if kind != "original":
        source, rows = transform(source,kind)
        (folder/"basis.json").write_text(json.dumps(rows,indent=2))
    target = folder/"nav.hlsl"
    target.write_text(source,encoding="utf-8")
    compiler = tools.SDK/"dxc.exe"
    subprocess.run([compiler,"-T","cs_6_0","-E","main","-HV","2021","-O3","-I",HD,
                    "-Fo","navigation.dxil",target],check=True,cwd=folder)
    raw = subprocess.check_output([compiler,"-dumpbin",folder/"navigation.dxil"]).decode()
    linked = tools.fuse_native(raw,(HD/"native.ll").read_text())
    (folder/"combined.ll").write_text(linked,encoding="utf-8",newline="\n")
    subprocess.run([HD/"shader_tool.exe","assemble","combined.ll","combined.dxil",tools.SDK],
                   check=True,cwd=folder)
    binary = folder/"combined.dxil"
    stats = inspect(binary)
    print(kind,stats,flush=True)
    if kind == "original" and binary.read_bytes() != (HD/"combined.dxil").read_bytes():
        raise ValueError("Original HD13 is not byte-reproducible")
    if kind != "original" and (stats["doubles"] or stats["double_extensions"] or stats["fp64_instructions"]):
        raise ValueError("Unexpected FP64 requirement")
    if kind == "portable" and (stats["int64"] or stats["integer64_math"]):
        raise ValueError("Unexpected 64-bit integer requirement")
    original = (tools.MOD/"data/hd/shaders/cs_light_bin_c.bin").read_bytes()
    (folder/"cs_light_bin_c.bin").write_bytes(tools.replace_kernel(original,binary.read_bytes()))
    (folder/"shader.json").write_text(json.dumps(stats,indent=2))
    return stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only",choices=VARIANTS)
    args = parser.parse_args()
    for name,digest in tools.FROZEN.items():
        tools.checked(HD/name,digest)
    for variant in ([args.only] if args.only else VARIANTS):
        compile_variant(variant)


if __name__ == "__main__":
    main()
