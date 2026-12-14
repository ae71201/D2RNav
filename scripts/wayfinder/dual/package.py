"""Assemble two graphics variants from the same verified 95039 core, offline."""

import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys
import zipfile

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from scripts.wayfinder.compat.pso.check import Package, u32
from scripts.wayfinder.core import build
from scripts.wayfinder.core.verify import require, verify_resources
from scripts.wayfinder.dual.frames import KERNEL, VERSION


CORE = build.OUT
OUT = build.ARTIFACTS / "WayfinderDual2"
T3 = build.ARTIFACTS / "WayfinderSeedT3"
T3_MANIFEST = "8daed97c2600aa34b2d50a69e4123a1c4b5de09bee9a72edcd43e3157894e96a"
SEED, HD = "D2RNavP", "D2RNavM"
VARIANTS = (SEED, HD)
PLAYER = "data/hd/character/player/"
SHADER = "data/hd/shaders/"
BIN = SHADER + "cs_light_bin_c.bin"
GRID = SHADER + "cs_light_grid_c.bin"
BILL = "ps_popcorn_uber_billboard_p.bin"
GRAPHICS = {
    SEED: {BILL: OUT / "particle" / BILL},
    HD: {key: OUT / "hd/shaders" / key for key in (
        BILL, "ps_compose_p.bin", "ps_transparent_resolve.bin", "vs_transparent_resolve.bin")},
}
EFFECT = {
    SEED: "data/hd/env/guide_panel/particles/e.particles",
    HD: "data/hd/env/way_locator/particles/wayfinder.particles",
}
ASSETS = {
    SEED: {EFFECT[SEED], "data/hd/env/guide_panel/textures/e.texture",
           "data/hd/env/guide_panel/common/panel_grayscale.texture",
           "data/hd/env/guide_panel/common/panel_neutral.texture"},
    HD: {EFFECT[HD], "data/hd/env/way_locator/textures/automap_payload_signature.texture",
         "data/global/ui/layouts/automaphd.json", "data/hd/global/ui/automap/units.sprite",
         "data/hd/global/ui/automap/units.lowend.sprite"},
}


def read_json(path):
    return json.loads(path.read_bytes())


def check_reports(manifest, validation, compatibility):
    for report in (validation, compatibility):
        require(all(report[k] == manifest[k] for k in ("shader", "archive", "sfi0")),
                "Stale validation or compatibility report")
    require(validation["files"] == len(manifest["files"]) == 137
            and validation["light_checks"] == 30 and validation["timing_pairs"] > 0
            and validation["replays"] == {"report.json": 24631, "report-variants.json": 1024,
                                          "report-quick.json": 475}, "Incomplete core validation")
    require(manifest["shader"] == KERNEL and int(manifest["abi"], 16) == VERSION >> 8
            and compatibility["threads"] == manifest["threads"] == [8, 4, 4]
            and compatibility["changed"] == [BIN] and manifest["sfi0"] == "0x0",
            "Expected the 128-thread compatibility release")
    for key, vendor in (("nvidia", "0x10de"), ("intel", "0x8086")):
        result = compatibility["adapters"][key]
        require(result["device"]["vendor"] == vendor and result["frames"] == 26249
                and result["failures"] == 0 and result["native_light_controls"] == 30
                and set(result["pso_median_ms"]) == {Path(BIN).name, Path(GRID).name},
                f"Incomplete {key} compatibility check")


def components(doc):
    return (c for entity in doc["entities"] for c in entity["components"])


def check_maps(files):
    waypoints, fixed, references = Counter(), [], set()
    for key, raw in files.items():
        if key.startswith("data/hd/objects/waypoint_portals/"):
            lamps = [c for c in components(json.loads(raw)) if c.get("name") == "wayfinder_act"]
            require(len(lamps) == 1 and lamps[0]["type"] == "PointLightDefinitionComponent", key)
            waypoints[lamps[0]["radius"]] += 1
        elif key.startswith("data/hd/env/preset/"):
            references.update(p.decode() for p in re.findall(
                rb"data/hd/env/special/wayfinder/[\w/.]+", raw))
            for entity in json.loads(raw)["entities"]:
                if entity["name"].startswith("wayfinder_fixed_"):
                    index = int(entity["name"].split("_")[-1])
                    require(entity["components"][1]["radius"] == index + .625, key)
                    fixed.append(index)
    require(waypoints == dict(zip((n + .625 for n in range(305, 310)), (2, 4, 2, 2, 4))),
            "Missing waypoint markers")
    require(sorted(fixed) == list(range(310, 323)), "Fixed scene markers changed")
    require(len(references) == 87 and references == {
        key for key in files if key.startswith("data/hd/env/special/wayfinder/")
    }, "Town preset dependency mismatch")


def validated_core():
    manifest = read_json(CORE / "manifest.json")
    check_reports(manifest, read_json(CORE / "validation.json"), read_json(CORE / "compatibility.json"))
    # This is the read-only part of core/verify.py. It checks the archive,
    # the actual kernel inside the bin and all 137 files against HD13.
    verify_resources(manifest)
    files = {k: build.checked(CORE / "core" / k, sha) for k, sha in manifest["files"].items()}
    check_maps(files)
    return manifest, files


def merge_player(base, donor, effect):
    """Allow just the final VFX entity and its declared dependencies."""
    player, source = json.loads(base), json.loads(donor)
    markers = [c for c in components(source) if c.get("radius") == 47.625]
    require(len(markers) == 1 and markers[0]["name"] in ("nav_actor", "wayfinder_origin"),
            "Missing or duplicate player marker")
    markers[0]["name"] = "wayfinder_origin"
    actor = source["entities"][-1]
    vfx, joint = actor["components"]
    require(vfx["type"] == "VfxDefinitionComponent" and vfx["filename"] == effect
            and joint["type"] == "EntityAttachmentDefinitionComponent" and joint["targetbone"]
            and all(e["id"] != actor["id"] for e in player["entities"]), "Invalid VFX attachment")
    player["entities"].append(actor)
    player["dependencies"]["particles"].append({"path": effect})
    if effect == EFFECT[HD]:
        textures = player["dependencies"]["textures"]
        added = source["dependencies"]["textures"][len(textures):]
        require(len(added) == 5, "HD13 carrier texture dependencies changed")
        textures.extend(added)
    require(source == player, "Donor changed unrelated player data")
    return json.dumps(player, ensure_ascii=False, separators=(",", ":")).encode()


def resources(name, core):
    if name == SEED:
        donor, index = T3, json.loads(build.checked(T3 / "installed.json", T3_MANIFEST))
    else:
        donor = build.HD
        index = json.loads(build.checked(donor / "manifest.json", build.FROZEN["manifest.json"]))
    root = donor / "mods" / donor.name / (donor.name + ".mpq")
    files = core.copy()
    for path in ASSETS[name]:
        files[path] = build.checked(root / path, index[path])
    effect = EFFECT[name]
    textures = {x.decode() for x in re.findall(rb"data/hd/env/[\w/.]+\.texture", files[effect])}
    require(textures == {k for k in ASSETS[name] if k.endswith(".texture")},
            "Missing or unexpected local texture")
    for key in core:
        if key.startswith(PLAYER):
            files[key] = merge_player(core[key], build.checked(root / key, index[key]), effect)
    files["modinfo.json"] = json.dumps({"name": name, "savepath": "../"}).encode()
    require({k for k in core if files[k] != core[k]} == {k for k in core if k.startswith(PLAYER)},
            "Unexpected core modification")
    return files


def checked_graphics(name, key, path):
    """Compare the published permutations with the graphics replay inputs."""
    pack, stock = Package(path), Package(build.HD / key)
    fixture = OUT / ("particle/fixture" if name == SEED else "hd/clean-fixture")
    if key == BILL:
        expected = {i: f"ps{i}.dxbc" for i in range(3456, 4032) if i % 24 >= 12}
    elif key == "ps_compose_p.bin":
        expected = {i: f"compose{i}.dxbc" for i in range(6)}
    else:
        expected = {0: "vsresolve.dxbc" if key.startswith("vs_") else "resolve0.dxbc"}
    require(pack.count == stock.count == (4608 if key == BILL else len(expected))
            and u32(pack.raw, 24) == len(pack.raw), f"Invalid package {path}")
    guiding = (VERSION + 3).to_bytes(4, "little")
    for i in range(pack.count):
        actual, native = pack[i], stock[i]
        require(actual.binding == native.binding, f"Changed binding in {key}/{i}")
        if i not in expected:
            require(actual.code == native.code, f"Unexpected graphics change in {key}/{i}")
            continue
        require(actual.code != native.code and actual.code == (fixture / expected[i]).read_bytes(),
                f"Untested permutation {key}/{i}")
        require(actual.metadata()["shader_model"] == "5.0", f"Not SM5: {key}/{i}")
        if key == BILL:
            require(b"1VAN" not in actual.code, f"Legacy NAV1 reader in {name}/{i}")
            # 192 visible variants read WF_GUIDING. The other 96 only hide the tagged carrier.
            require((guiding in actual.code) == (i % 144 // 24 >= 2), f"Invalid WF1 reader {name}/{i}")
    if key == BILL and name == SEED:
        for i in (3516, 3804):
            require(pack[i].code == (path.parent / f"packed-{i}.cso").read_bytes(),
                    f"Particle replay mismatch at {i}")
    elif key == BILL:
        require(pack[3591].code == (fixture.parent / "carrierPS.cso").read_bytes(),
                "HD carrier replay mismatch")
    return pack.raw


def verify_members(archive, prefix, hashes):
    with zipfile.ZipFile(archive) as z:
        require(sorted(z.namelist()) == sorted(prefix + key for key in hashes),
                "Missing, extra or duplicate package members")
        for key, digest in hashes.items():
            require(build.digest(z.read(prefix + key)) == digest, f"Bad ZIP member: {key}")


def output_json(path, value, write):
    if write:
        path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8", newline="\n")
    require(read_json(path) == value, f"Stale manifest: {path}")


def package(name, files, write):
    root = OUT / "mods" / name / (name + ".mpq")
    archive = OUT / (name + "-Hell.zip")
    prefix = root.relative_to(OUT).as_posix() + "/"
    hashes = {key: build.digest(files[key]) for key in sorted(files)}
    if write:
        for key, data in files.items():
            dest = root / key
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
    staged = {p.relative_to(OUT).as_posix() for p in root.parent.rglob("*") if p.is_file()}
    require(staged == {prefix + key for key in hashes}, f"Unexpected files in {root.parent}")
    for key, digest in hashes.items():
        require(build.digest((root / key).read_bytes()) == digest, f"Staging mismatch: {key}")
    if write:
        with zipfile.ZipFile(archive, "w") as z:
            for key in hashes:
                z.writestr(zipfile.ZipInfo(prefix + key), files[key], zipfile.ZIP_DEFLATED)
    verify_members(archive, prefix, hashes)
    output_json(OUT / "manifests" / (name + ".json"), hashes, write)
    result = dict(files=len(files), bytes=archive.stat().st_size,
                  sha256=build.digest(archive.read_bytes()))
    print(archive, result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--resources-only", action="store_true", help="Check inputs without graphics or writes")
    mode.add_argument("--check", action="store_true", help="Reverify the two outputs without writing")
    args = parser.parse_args()
    manifest, core = validated_core()
    products = {name: resources(name, core) for name in VARIANTS}
    common = [k for k in core if not k.startswith(PLAYER)]
    require(len(common) == 129 and all(products[SEED][k] == products[HD][k] == core[k]
                                       for k in common), "Core identity check failed")
    print("Verified 137 core resources, 129 unchanged, 8 merged players per variant")
    if args.resources_only:
        return
    for name, files in products.items():
        for key, path in GRAPHICS[name].items():
            files[SHADER + key] = checked_graphics(name, key, path)
        require(len(files) == (143 if name == SEED else 147), f"Incorrect file count: {name}")
    require(products[HD][SHADER + BILL] != products[SEED][SHADER + BILL], "Identical graphics paths")
    write = not args.check
    if write:
        (OUT / "manifests").mkdir(exist_ok=True, parents=True)
    deliveries = {name: package(name, files, write) for name, files in products.items()}
    deliveries["core"] = {k: manifest[k] for k in ("build", "abi", "threads", "shader", "archive")}
    deliveries["core"]["compute"] = {k: manifest["files"][k] for k in (BIN, GRID)}
    output_json(OUT / "manifests/delivery.json", deliveries, write)


if __name__ == "__main__":
    main()
