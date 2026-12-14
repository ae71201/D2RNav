"""Audit the three layers against the exact bytes tested. No GPU or game writes."""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3] / "artifacts/WayfinderCompat"


def require(ok, label):
    if not ok:
        raise ValueError(label)


def load(path):
    return json.loads((ROOT / path).read_bytes())


def sha(path):
    return hashlib.sha256((ROOT / path).read_bytes()).hexdigest()


def devices(report):
    items = {d["index"]: d for d in report["inventory"]}
    return {items[i]["vendor"]: (str(i), items[i]) for i in report["tested"]}


def main():
    installed = load("pso/installed.json")
    graphics = load("pso/graphics.json")
    gpus = devices(installed)
    require({"0x10de", "0x8086"} <= gpus.keys(), "Both NVIDIA and Intel are required for this comparison")
    results = {"compute": {}, "graphics": {}, "runtime": {}}
    for vendor, (_, device) in gpus.items():
        idx, other = devices(graphics)[vendor]
        require(device == other, "Graphics adapter changed")
        counts = {}
        for name, inventory in graphics["graphics"].items():
            ok = inventory["adapters"][idx]["counts"].get("0x00000000", 0)
            require(ok == len(inventory["cases"]), name)
            counts[name] = ok
        require(sum(counts.values()) == 625, "Missing graphics pairs")
        results["graphics"][device["name"]] = counts

    by_hash = {}
    for tag in ("hd13", "core128", "core128-i64", "core128-extended"):
        report = load(f"pso/{tag}.json")
        for record in report["compute"].values():
            by_hash[record["sha256"]] = report, record
    original = sha("original/combined.dxil")
    require(original == installed["compute"]["WayfinderHD13/cs_light_bin_c"]["sha256"],
            "HD13 rebuild differs from the installed shader")
    reference = load("runtime/nvidia-hd13-full/report.json")
    require(reference["failures"] == 0 and reference["shader_sha256"] == original, "HD13 oracle")
    for family in ("", "core128/"):
        variants = ["original", "precomputed", "portable"]
        if family:
            variants.append("extended")
        for name in variants:
            key = family + name
            digest = sha(f"{key}/combined.dxil")
            report, pso = by_hash[digest]
            meta = load(f"{key}/shader.json")
            require(meta["sha256"] == digest and meta["sfi0"] == pso["sfi0"], key)
            require(int(meta["sfi0"],16) == {"original": 0x8021, "precomputed": 0x8000}.get(name,0), key)
            if name in ("portable", "extended"):
                require(meta["fp64_instructions"] == meta["integer64_math"] == 0, key)
            results["compute"][key] = {"bytes": meta["bytes"], "sha256": digest, "sfi0": meta["sfi0"]}
            for vendor, short in (("0x10de","nvidia"), ("0x8086","intel")):
                idx, device = devices(report)[vendor]
                require(device == gpus[vendor][1], f"Adapter or driver changed: {key}")
                sample = pso["adapters"][idx]
                expected = "0x80070057" if name == "original" and not device["fp64"] else "0x00000000"
                require(len(sample["samples"]) >= 3 and all(s["hr"] == expected for s in sample["samples"]),
                        f"Unexpected PSO result: {key}/{short}")
                results["compute"][key][short+"_pso_ms"] = sample["median_ms"]
                if name == "original":
                    continue
                suffix = {"portable":"", "precomputed":"-precomputed",
                          "extended":"-extended-vs-portable"}[name]
                path = (f"runtime/core128/{short}-full-variants{suffix}" if family
                        else f"runtime/{short}-{name}-full")
                runtime = load(f"{path}/report.json")
                require(runtime["gpu"] == device["name"], path)
                require(runtime["failures"] == 0 and runtime["checks"] == 26249
                        and runtime["native_light_controls"] == 30, path)
                require(runtime["benchmark_grid"] == [30,17] and runtime["rounds"] == 24, path)
                if family:
                    require(runtime["sha256"][name] == digest, path)
                    control = "portable" if name == "extended" else "original"
                    require(runtime["sha256"][control] == sha(f"{family}{control}/combined.dxil"), path)
                    input_key = runtime["hd13_reference_key"]
                else:
                    require(runtime["shader_sha256"] == digest and runtime["hd13_sha256"] == original, path)
                    input_key = runtime["input_key"]
                require(input_key == reference["input_key"], "Replay inputs changed")
                results["runtime"][key + "/" + short] = {
                    "report": path + "/report.json", "checks": runtime["checks"],
                    "failures": runtime["failures"], "summary": runtime["summary"]}
    for name, digest in load("core128/sources.json").items():
        require(sha("core128/source/"+name) == digest, "Snapshot drift: "+name)
    math = load("math/planes.json")
    require(math["mismatches"] == 0 and len(math["by_k"]) == 11 and math["tests"] >= 132000, "CPU lattice")
    results["math"] = math
    (ROOT/"verified.json").write_text(json.dumps(results,indent=2)+"\n")
    print(len(results["compute"]), "shaders,", len(results["runtime"]), "candidate/device replays verified")


if __name__ == "__main__":
    main()
