"""Check that the staged files, ZIP, GPU replays and timings refer to one build."""
import csv
import json
import struct
import zipfile

if __package__:
    from .build import ARTIFACTS, FROZEN, HD, OUT, checked, digest, feature_mask
else:
    from build import ARTIFACTS, FROZEN, HD, OUT, checked, digest, feature_mask


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify_resources(manifest):
    root = OUT / "core"
    files = manifest["files"]
    baseline = json.loads(checked(HD / "manifest.json", FROZEN["manifest.json"]))
    kernel = checked(OUT / "combined.dxil", manifest["shader"])
    require(hex(feature_mask(kernel)) == manifest["sfi0"], "Incompatible compute feature mask")
    archive = OUT / "WayfinderCore-95039.zip"
    checked(archive, manifest["archive"])
    require(manifest["build"] == 95039 and manifest["abi"] == "574601"
            and manifest["threads"] == [8, 4, 4], "Unexpected ABI or thread group")
    require(len(files) == 137 and set(files) == {
        p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()
    }, "Unexpected staging files")
    shaders = {"data/hd/shaders/cs_light_bin_c.bin", "data/hd/shaders/cs_light_grid_c.bin"}
    require({f for f in files if "/shaders/" in f} == shaders, "Unexpected shader set")
    players = 0
    with zipfile.ZipFile(archive) as z:
        require(sorted(z.namelist()) == sorted(files), "Missing or duplicate ZIP entries")
        for name, expected in files.items():
            raw = checked(root / name, expected)
            require(z.read(name) == raw and b"way_locator" not in raw, name)
            if name.endswith("/cs_light_bin_c.bin"):
                # Read the single permutation back out of the actual archive payload.
                word = lambda i: struct.unpack_from("<I", raw, i)[0]
                table = raw.index(b"PRM[PRM[")
                start = table + word(table+20) + word(table+28)
                require(word(24) == len(raw) and word(table+8) == 1
                        and start + word(start+24) == len(raw)
                        and raw[start+92:] == kernel, "Packaged shader differs from replay")
            elif name.startswith("data/hd/character/player/"):
                original = json.loads((ARTIFACTS / "Wayfinder/original" / name).read_bytes())
                player = json.loads(raw)
                components = next(e for e in player["entities"] if e["name"] == "entity_root")["components"]
                marker = components.pop()
                require(marker["name"] == "wayfinder_origin" and marker["radius"] == 47.625
                        and player == original, f"Unexpected player changes in {name}")
                players += 1
            else:
                require(expected == baseline[name], f"Changed scene resource: {name}")
    require(players == 8, "Incomplete player set")


def verify():
    manifest = json.loads((OUT / "manifest.json").read_bytes())
    verify_resources(manifest)
    shader = manifest["shader"]
    baseline = FROZEN["combined.dxil"]
    reports = {}
    for suffix, frames, levels in (("", 24631, 136), ("-variants", 1024, 3), ("-quick", 475, 136)):
        path = OUT / "tests" / f"report{suffix}.json"
        r = json.loads(path.read_bytes())
        require(r["baseline"] == baseline and r["shader"] == shader, f"Stale {path}")
        require(r["frames"] == frames and r["levels"] == levels and r["failures"] == 0
                and not r["failed_groups"] and not r["first_errors"], f"Failed replay: {path}")
        reports[path.name] = frames
    bench = json.loads((OUT / "bench/report.json").read_bytes())
    hashes = bench["shader_sha256"]
    require(hashes["candidate"] == shader and hashes["baseline"] == baseline
            and hashes["stock"] == digest((HD / "native.cso").read_bytes()), "Stale benchmark")
    require(len(bench["native_light_checks"]) == 30, "Incomplete lighting controls")
    with (OUT / "bench/pairs.csv").open(newline="") as f:
        pairs = list(csv.DictReader(f))
    require(len(bench["summary"]) == 19 and len(pairs) == 22 * bench["rounds"]
            and all(sum(p["scene"] == label for p in pairs) == stats["n"]
                    for label, stats in bench["summary"].items()), "Incomplete GPU timings")
    result = dict(shader=shader, sfi0=manifest["sfi0"], archive=manifest["archive"], files=len(manifest["files"]),
                  replays=reports, light_checks=30, timing_pairs=len(pairs))
    (OUT / "validation.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    verify()
