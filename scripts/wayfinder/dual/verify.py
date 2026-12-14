"""Bind both device replays, reference frames and PSO results to the two ZIPs."""

from hashlib import sha256
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from scripts.wayfinder.dual.package import OUT, SEED, HD, VARIANTS, BILL, SHADER, read_json, require


def check_particle_frames(report, size):
    # T5 verifies visible guides and unchanged background frames separately.
    require((report.get("checked_guides"), report.get("identical_stock")) == (288, 56),
            f"Incomplete particle comparisons at {size}")
    return report["checked_guides"] + report["identical_stock"]


def check_map_scaling(stress, gpu, shaders):
    require(stress["gpu"] == gpu and stress["shaders"] == shaders,
            "Scaling test was run on a different device or shader set")
    total = 0
    for height in ("540", "720", "1080"):
        rows = stress[height]
        require(set(map(int, rows)) == {4, *range(75,84), 100,101,102}, "Missing map controls")
        for row in rows.values():
            require(row["cases"] == 5 * row["zero_phase_cases"] > 0 and
                    not row["hd15_hidden"] and not row["label_mismatch"],
                    "Map missing or changed during resampling")
            total += row["cases"]
    # Confirm the fixture still exhibits the original symptom, not just
    # a passing comparison on unscaled data.
    for area in (76, 78, 80, 81):
        row = stress["720"][str(area)]
        require(row["hd14_zero_phase_hidden"] == row["zero_phase_cases"],
                "Expected HD14 scaling failure was not reproduced")
    for area in (4, 83, 100, 101, 102):
        require(stress["720"][str(area)]["hd14_zero_phase_hidden"] == 0,
                "HD14 control changed")
    return total


def check_resolutions(adapter, gpu, shaders):
    hd = read_json(OUT / "hd/resolutions" / (adapter + ".json"))
    particle = read_json(OUT / "particle/resolutions/report.json")
    require(hd["gpu"] == particle[adapter]["gpu"] == gpu and
            hd["shaders"] == shaders[HD] and particle["shader_sha256"] == shaders[SEED][BILL],
            f"Resolution test mismatch on {adapter}")
    # Use the common native UI modes as regression controls. Additional
    # cropped and undersized cases remain observations, not release gates.
    native = [(1280,720), (1366,768), (1600,900), (1920,1080), (2560,1440),
              (3840,2160), (1024,768), (1280,800), (1920,1200), (2560,1080), (3440,1440)]
    scaled = [(1920,1080,1280,720), (1920,1080,960,540), (2560,1440,1280,720),
              (3840,2160,2560,1440), (3840,2160,1920,1080), (3840,2160,1280,720),
              (3440,1440,1720,720)]
    inputs = [(*size,*size) for size in native] + scaled
    rows = {tuple(r["size"]): r for r in hd["cases"]}
    for mode in inputs:
        w,h,sw,sh = mode
        r = rows[mode]
        require(r["center"] == 9 and r["corner"] == 2 and r["silent"] and
                not (r["wrong"] or r["leaks"] or r["data"]) and len(r["checks"]) == 13,
                f"HD resolution failure {adapter} {mode}")
        key = f"{w}x{h}" + (f"_from_{sw}x{sh}" if mode in scaled else "")
        p = particle[adapter]["modes"][key]
        require(not p["cropped"] and not p["missing_ink"] and
                all(not v["outside"] for v in p["cards"].values()),
                f"Particle resolution failure {adapter} {mode}")
    return dict(common_passed=len(inputs), hd_cases=len(rows),
                particle_cases=len(particle[adapter]["modes"]))


def verify():
    subprocess.run([sys.executable, "-B", "-X", "utf8", str(Path(__file__).with_name("package.py")),
                    "--check"], check=True)
    pso = read_json(OUT / "pso/report.json")
    delivery = read_json(OUT / "manifests/delivery.json")
    coverage = read_json(OUT / "coverage.json")
    require(pso["delivery"] == delivery and coverage["kernel"] == delivery["core"]["shader"],
            "Mismatched compute, delivery or PSO results")
    inputs = {k: sha256((OUT / k).read_bytes()).hexdigest() for k in ("frames.bin", "extra.bin")}
    audit = coverage["audit"]
    resampled = read_json(OUT / "transport/summary.json")
    sim = resampled["totals"]["single_row_6px"]
    require(resampled["kernel"] == coverage["kernel"] and
            sim["phase_pass"] == sim["phase_total"] == 7399200, "Incomplete resampling simulation")
    require(audit["levels"] == 136 and audit["records"] == 26249 and
            audit["wire"]["exactRoundTrips"] == audit["status"]["3"] and
            audit["wire"]["extended"] == audit["wire"]["truncatedRejected"],
            "Incomplete packet verification")
    shaders = {}
    for mod in VARIANTS:
        manifest = read_json(OUT / f"manifests/{mod}.json")
        packed = {key: digest for key, digest in manifest.items() if key.startswith(SHADER)}
        require(packed == pso["shader_files"][mod], f"Unverified PSO inputs for {mod}")
        shaders[mod] = {key.removeprefix(SHADER): digest for key, digest in packed.items()
                        if key not in delivery["core"]["compute"]}

    stats = {}
    for index in pso["tested"]:
        device = next(d for d in pso["inventory"] if d["index"] == index)
        vendor = device["vendor"]
        intel = vendor == "0x8086"
        require(pso["summary"][str(index)]["passed"], f"PSO failure on {device}")
        particle = read_json(OUT / ("particle/intel/report.json" if intel else "particle/report.json"))
        hd = read_json(OUT / ("hd/intel-report.json" if intel else "hd/report.json"))
        stress = read_json(OUT / ("hd/stress-intel.json" if intel else "hd/stress.json"))
        probes = check_map_scaling(stress, device["name"], shaders[HD])
        require("0x" + particle["adapter"]["vendor"] == vendor and
                "0x" + particle["adapter"]["device"] == device["device"],
                f"Unexpected particle replay adapter for {device}")
        require({BILL: particle["shader_sha256"]} == shaders[SEED] and hd["shaders"] == shaders[HD],
                "Graphics stages changed after replay")
        require(hd["inputs"] == inputs == {k + ".bin": particle[k + "_sha256"]
                                            for k in ("frames", "extra")}, "Different capture inputs")
        particle_frames = 0
        for size in ("1080", "720"):
            p, h = particle[size], hd[size]
            particle_frames += check_particle_frames(p, size)
            require(p["panel_samples"][0] == "panel 255 255 255 -> 71 71 71"
                    and p["panel_samples"][2] == "panel 255 255 255 -> 255 255 255",
                    "Unexpected particle blending")
            require(h["gpu"] == device["name"] and h["frames"] == (389 if intel else 401) and
                    h["green_changed"] == 0 and h["packets"] == 356,
                    f"Incomplete HD comparisons at {size}")
        dimensions = check_resolutions("intel" if intel else "nvidia", device["name"], shaders)
        stats[vendor] = dict(adapter=device["name"], particle_frames=particle_frames, hd_resampling=probes,
                             resolutions=dimensions,
                             hd_frames=hd["1080"]["frames"] + hd["720"]["frames"],
                             pso=pso["summary"][str(index)])
    require(set(stats) == {"0x10de", "0x8086"}, "Incomplete adapter coverage")
    return dict(delivery=delivery, tested=stats, frames=inputs, capture=coverage["captureSHA256"],
                targets=audit["activeTargets"], in_game=False)


if __name__ == "__main__":
    import json
    result = verify()
    (OUT / "validation.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(result["tested"])
