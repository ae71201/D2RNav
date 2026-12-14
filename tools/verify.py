"""Verify the two distribution archives and replay the public WF1 samples."""
import hashlib
import json
from pathlib import Path
import struct
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/wayfinder/dual"))
import wire


def check(ok, message):
    if not ok:
        raise ValueError(message)


def verify_archives():
    folder = ROOT / "packages"
    sums = {name: digest for digest, name in
            (line.split() for line in (folder / "SHA256SUMS").read_text().splitlines())}
    manifests = []
    for name, count in (("D2RNavP", 143), ("D2RNavM", 147)):
        archive = folder / (name + "-Hell.zip")
        check(hashlib.sha256(archive.read_bytes()).hexdigest() == sums[archive.name], name)
        files = json.loads((folder / (name + ".json")).read_text())
        manifests.append(files)
        prefix = f"mods/{name}/{name}.mpq/"
        with zipfile.ZipFile(archive) as z:
            check(len(files) == count and sorted(z.namelist()) ==
                  sorted(prefix + key for key in files), "archive layout")
            for key, expected in files.items():
                data = z.read(prefix + key)
                check(hashlib.sha256(data).hexdigest() == expected, key)
            check(json.loads(z.read(prefix + "modinfo.json")) ==
                  dict(name=name, savepath="../"), "modinfo")
            check(z.read(prefix + "data/global/dataversionbuild.txt") == b"95039", "build")
        print(name, count, "files verified")
    for key in ("cs_light_bin_c.bin", "cs_light_grid_c.bin"):
        path = "data/hd/shaders/" + key
        check(manifests[0][path] == manifests[1][path], path)


def replay():
    data = (ROOT / "docs/frames.bin").read_bytes()
    check(len(data) == 136 * 4096, "capture size")
    active = targets = 0
    for level, row in enumerate(struct.iter_unpack("<1024I", data), 1):
        check(row[239] == level, "frame order")
        bits = wire.encode(row)
        result = wire.decode(bits)
        mask = row[225] >> 8 & 255
        if not mask:
            check(result is None and row[236] == wire.GUIDING - 1, level)
            continue
        active += 1
        check(result and result["area"] == level and result["valid"] == mask, level)
        check(result["approx"] == (row[225] >> 16 & 255), level)
        for i, point in enumerate(result["targets"]):
            if mask & (1 << i):
                targets += 1
                label = (row[252 + i // 4] >> (8 * (i % 4))) & 255
                xy = tuple(sum(sign * ((row[index] >> shift) & 65535)
                               for index, sign in ((244+i, 1), (240, 1), (228, -1)))
                           for shift in (0, 16))
                check(point == (label, *xy), (level, i))
        bad = bytearray(bits)
        bad[4] ^= 1
        check(wire.decode(bad) is None, "checksum")
    print("136 areas,", active, "guiding frames,", targets, "targets verified")


if __name__ == "__main__":
    verify_archives()
    replay()
