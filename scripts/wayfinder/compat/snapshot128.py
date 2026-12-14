"""Apply the HD13 experiment to a read-only capture of the 128-thread development source."""
import argparse
import hashlib
import json
import subprocess
from zipfile import ZipFile
from pathlib import Path
import re

from experiment import HD, OUT, inspect, tools, transform
from link import extended_product


ROOT = OUT / "core128"
SNAPSHOT = ROOT / "source"


def capture():
    # The production tree now contains the selected candidate. A rerun
    # must use the exact pre-migration snapshot, never the new kernel.
    with ZipFile(OUT/"backup-a8648edb/source.zip") as archive:
        files = {Path(name): archive.read(name) for name in archive.namelist()
                 if name.endswith((".hlsl", ".hlsli"))}
    if "WORKERS 128" not in files[Path("kernel.hlsl")].decode("utf-8"):
        raise ValueError("Not the 128-thread contract")
    for key, blob in files.items():
        dest = SNAPSHOT / key
        dest.parent.mkdir(exist_ok=True, parents=True)
        dest.write_bytes(blob)
    manifest = {key.as_posix(): hashlib.sha256(blob).hexdigest() for key, blob in files.items()}
    (ROOT / "sources.json").write_text(json.dumps(manifest, indent=2, sort_keys=True))


def compile_copy(kind):
    folder = ROOT / kind
    source = folder / "source"
    recorded = json.loads((ROOT/"sources.json").read_bytes())
    for key, sha in recorded.items():
        blob = tools.checked(SNAPSHOT / key, sha)
        dest = source / key
        dest.parent.mkdir(exist_ok=True, parents=True)
        dest.write_bytes(blob)
    if kind != "original":
        seed = source / "seed/invert.hlsli"
        metadata = (source / "seed/tables.hlsli").read_text()
        text, rows = transform(seed.read_text(), kind, metadata=metadata)
        seed.write_text(text)
        (folder / "basis.json").write_text(json.dumps(rows,indent=2))
        if kind in ("portable", "extended"):
            # The current 128-worker map generator separately uses a 64-bit
            # multiply-high idiom. Reuse HD13's bit-exact 16-bit products.
            common = source / "map/common.hlsli"
            blob = common.read_text()
            pat = r"uint hiProduct\(uint a,uint b\)\s*\{[^}]+\}"
            function = re.search(pat, (HD/"nav.hlsl").read_text())[0]
            if kind == "extended":
                function = "[noinline] " + function
            blob, count = re.subn(pat, function, blob)
            if count != 1:
                raise ValueError("Cannot identify the map RNG high product")
            common.write_text(blob.replace("// Use the device's extended product. The seed solver already requires Int64.\n",""))
    dxc = tools.SDK / "dxc.exe"
    subprocess.run([dxc, "-T", "cs_6_0", "-E", "main", "-HV", "2021", "-O3", "-WX",
                    "-I", source, "-I", source/"map", "-Fo", "navigation.dxil", source/"kernel.hlsl"],
                   check=True, cwd=folder)
    raw = subprocess.check_output([dxc, "-dumpbin", folder/"navigation.dxil"]).decode()
    (folder/"raw.ll").write_text(raw)
    module = tools.fuse_native(extended_product(raw) if kind == "extended" else raw, (HD/"native.ll").read_text())
    (folder/"combined.ll").write_text(module)
    kernel = folder / "combined.dxil"
    subprocess.run([HD/"shader_tool.exe", "assemble", "combined.ll", kernel, tools.SDK],
                   check=True, cwd=folder)
    stats = inspect(kernel, threads="8,4,4")
    if kind in ("portable", "extended") and (int(stats["sfi0"], 16) & 0x8021 or stats["integer64_math"] or stats["fp64_instructions"]):
        raise RuntimeError("Portable variant still uses wide instructions")
    if kind != "original" and (stats["doubles"] or stats["double_extensions"]):
        raise RuntimeError("Candidate still requires double precision")
    if kind == "original":
        tools.checked(kernel, "a8648edba0dfd1c8fad727545bd71f3c4ff974c50fd83b0e41282ebe18f98ce9")
    print(kind,stats,flush=True)
    (folder/"shader.json").write_text(json.dumps(stats,indent=2))
    return kernel


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", choices=["original", "precomputed", "portable", "extended"])
    parser.add_argument("--capture", action="store_true", help="Refresh the isolated development snapshot")
    args = parser.parse_args()
    if args.capture or not (ROOT/"sources.json").exists():
        capture()
    for name in [args.only] if args.only else ["original","precomputed","portable","extended"]:
        compile_copy(name)
