"""Bind the ZIP, archived baseline, both hardware runs and PSO measurements."""

import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from scripts.wayfinder.core import build, verify
from scripts.wayfinder.compat.pso.check import Package
from scripts.wayfinder.compat.verify import ROOT, devices, load, require, sha


def check_release():
    verify.verify()
    manifest = json.loads((build.OUT/"manifest.json").read_bytes())
    previous = load("backup-a8648edb/manifest.json")
    require(sha("backup-a8648edb/WayfinderCore-95039.zip") == previous["archive"], "Invalid backup")
    require(previous["shader"] == sha("core128/original/combined.dxil"), "Wrong 128-worker control")
    require(set(manifest["files"]) == set(previous["files"]), "Resource list changed")
    changed = [k for k, v in manifest["files"].items() if v != previous["files"][k]]
    require(changed == ["data/hd/shaders/cs_light_bin_c.bin"], f"Non-kernel changes: {changed}")
    digest = manifest["shader"]
    pso = load("pso/release.json")
    gpu = devices(pso)
    require(len(pso["compute"]) == 2 and {"0x10de","0x8086"} <= gpu.keys(), "Incomplete hardware matrix")
    reports = {}
    for path, stage in pso["compute"].items():
        name = Path(path).name
        package = Package(build.OUT/"core/data/hd/shaders"/name)
        require(package.count == 1 and package[0].metadata()["sha256"] == stage["sha256"], name)
        if name == "cs_light_bin_c.bin":
            require(stage["sha256"] == digest and stage["sfi0"] == "0x0", "Unexpected final features")
        for vendor, short in (("0x10de","nvidia"), ("0x8086","intel")):
            idx, dev = gpu[vendor]
            trial = stage["adapters"][idx]
            require(len(trial["samples"]) >= 3 and all(r["hr"] == "0x00000000" for r in trial["samples"]),
                    f"{name}/{short} failed")
            reports.setdefault(short, {"device": dev, "pso_median_ms": {}})["pso_median_ms"][name] = trial["median_ms"]

    for short, info in reports.items():
        folder = f"runtime/release/{digest[:16]}/{short}-full-variants-release"
        r = load(folder+"/report.json")
        require(r["gpu"] == info["device"]["name"] and r["sha256"]["release"] == digest
                and r["sha256"]["original"] == previous["shader"], "Hardware replay version mismatch")
        require(r["checks"] == 26249 and r["native_light_controls"] == 30 and not r["failures"]
                and r["hd13_reference_key"] == load("runtime/nvidia-hd13-full/report.json")["input_key"],
                "Missing regression coverage")
        require(r["paired"] == (short == "nvidia"), "Unexpected reference selection")
        info.update(report=folder+"/report.json", frames=r["checks"], failures=r["failures"],
                    native_light_controls=r["native_light_controls"], timings=r["summary"])
    result = dict(shader=digest, previous=previous["shader"], archive=manifest["archive"],
                  changed=changed, sfi0=manifest["sfi0"], threads=manifest["threads"], adapters=reports)
    (build.OUT / "compatibility.json").write_text(json.dumps(result,indent=2)+"\n")
    print("Verified both adapters and final archive", manifest["archive"])


if __name__ == "__main__":
    check_release()
