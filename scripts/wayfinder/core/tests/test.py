"""Compare packaged Wayfinder solver outputs with HD13, without invoking graphics code.

Run with --reference-only to validate and freeze the HD13 oracle, or --shader
PATH to test a candidate DXIL blob. --quick exercises all levels on two seeds.
--variants runs a separate set of cold solver and work-partition edge cases.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
from d3d import replay, validate_reference
from fixtures import HD, MAPS, OUT, WF, frames, read

sys.path.insert(0, str(WF))
from catalog import catalog

MAGIC = 0x57460100
EMPTY = {73, 108, *range(131, 137)}


def xy(n):
    return n & 65535, n >> 16


def pack(x, y):
    return x | (y << 16)


def jungle_gate(world, level, target):
    """Use the actual common edge, without HD's 160-subtile quantization."""
    a, b = world[str(level)], world[str(target)]
    lo = [max(a[i], b[i]) for i in (0, 1)]
    hi = [min(a[i]+a[i+2], b[i]+b[i+2]) for i in (0, 1)]
    if lo == hi or any(l > h for l, h in zip(lo, hi)):
        return None
    return pack(*[(lo[i]+hi[i])//2 - a[i] for i in (0, 1)])


def targets(frame, row, scenes, maps):
    """Expand only in the test oracle. Do not clamp any relative positions."""
    lv = frame.level
    scene = scenes[lv-1]
    labels = scene["display"]
    raw = row[244:248]
    coords = [v-1 if v else None for v in raw]
    if lv in (76, 78):
        coords.pop()
        for slot in (3, 4):
            cell = (raw[3] >> (8*(slot-3)) & 255) - 1
            pt = pack(160*(cell%4), 160*(cell//4)) if cell >= 0 else None
            if frame.group in ("training", "holdout"):
                gate = jungle_gate(maps[str(frame.seed)], lv, labels[slot])
                if gate != pt:
                    raise ValueError(("HD13 border disagrees with the map", frame, gate, pt))
                pt = gate
            coords.append(pt)
    elif lv in (80, 81):
        coords.extend((pack(260, 135 if lv == 80 else 175), pack(200, 320)))
    elif lv == 92:
        if not raw[3] or coords[1] is None:
            raise ValueError(("Missing sewer entrances", frame))
        x, y = xy(coords[1])
        coords.pop()
        for shift in (0, 10):
            v = raw[3] >> shift
            coords.append(pack(x+30*((v & 31)-16), y+30*(((v >> 5) & 31)-16)))
    elif lv == 102 and coords[1] == pack(124, 38):
        coords[1] = pack(40, 65)
    elif lv == 124:
        # HD13 picked the opposite champion pack. Act V object preset 56
        # is the actual boss start in each of the four Nihl*.ds1 files.
        coords[0] = {
            pack(30, 208): pack(394, 205),
            pack(207, 393): pack(205, 20),
            pack(206, 32): pack(206, 391),
            pack(388, 216): pack(20, 205),
        }[coords[0]]
    points = {i: (label, pt) for i, (label, pt) in enumerate(zip(labels, coords, strict=True))
              if label and pt is not None}
    if bool(points) == (lv in EMPTY):
        raise ValueError(("Unexpected empty/nonempty scene", lv, points))
    if not scene["minTargets"] <= len(points) <= scene["maxTargets"]:
        raise ValueError(("Invalid target count", lv, points))
    if frame.gates:
        ox, oy = xy(row[240])
        actual = {(tid, ox+xy(pt)[0], oy+xy(pt)[1]) for tid, pt in points.values()}
        if not set(frame.gates) <= actual:
            raise ValueError(("HD13 exit not at surveyed opening", frame, actual))
    valid = sum(1 << i for i in points)
    approx = 0 if 103 <= lv <= 106 else scene["approximateMask"] & valid
    return points, valid, approx


def expected(f, r, scenes, maps):
    if f.level is None:
        state = 0 if f.seed is None else 1
        # Preserve optional act and camera hints, but an out-of-map frame
        # must not publish a previous area's labels, points or extent.
        values = {
            "status": MAGIC | state, "valid": 0, "approx": 0, "seed": f.seed or 0,
            "scene": 0, "origin": 0, "span": 0, "labels": 0,
            "position": 0, "fraction": 0,
        }
        values.update({f"target{i}": 0 for i in range(8)})
        return values
    points, valid, approx = targets(f, r, scenes, maps)
    labels = sum(label << (8*i) for i, (label, _) in points.items())
    values = {
        "status": MAGIC | (3 if valid else 2), "valid": valid, "approx": approx,
        "seed": f.seed, "act": (r[225] >> 8) & 7, "actor": (r[225] >> 5) & 1,
        "scene": f.level, "origin": r[240], "span": r[241], "logic": r[227],
        "position": r[228], "fraction": r[229], "labels": labels,
    }
    for i in range(8):
        values[f"target{i}"] = points.get(i, (0, 0))[1]
    return values


def exported(r):
    fields = {
        "status": r[236], "valid": r[225] >> 8 & 255, "approx": r[225] >> 16 & 255,
        "seed": r[217], "act": r[225] & 7, "actor": r[225] >> 24 & 1,
        "scene": r[239], "origin": r[240], "span": r[241], "logic": r[227],
        "position": r[228], "fraction": r[229], "labels": r[252] | (r[253] << 32),
    }
    fields.update({f"target{i}": r[244+i] for i in range(8)})
    return fields


def run(shader=None, quick=False, variant_suite=False):
    if variant_suite:
        from variants import variants
        data = list(variants())
    else:
        data = list(frames(quick))
    digest, ref_key, baseline = replay(HD/"combined.dxil", data, baseline=True)
    invalid = validate_reference(data, baseline)
    if invalid:
        raise ValueError(("Failed HD13 seed / geometry validation", len(invalid), invalid[:5]))
    scenes = catalog()[1]
    maps = read(MAPS/"all.json") | read(HD/"holdout.json")
    reference = [expected(f, r, scenes, maps) for f, r in zip(data, baseline, strict=True)]
    status = Counter(w["status"] & 3 for w in reference)
    if variant_suite:
        if set(status) != {0, 3}:
            raise ValueError("Missing valid or rejected cold observations")
    elif set(status) != {0, 1, 2, 3} or {v["scene"] for v in reference if v["status"] == MAGIC+2} != EMPTY:
        raise ValueError("Missing a state or an empty scene")
    groups = Counter(f.group for f in data)
    ids = {f.level for f in data if f.level}
    if ids != ({1, 103, 109} if variant_suite else set(range(1, 137))):
        raise ValueError("Incomplete scene coverage")
    report = dict(frames=len(data), levels=len(ids), states=status, groups=groups,
                  baseline=digest, reference_key=ref_key)
    print(f"HD13: {len(data)} frames, {len(ids)} levels, states {dict(status)}", flush=True)
    suffix = "-variants" if variant_suite else "-quick" if quick else ""
    if shader is None:
        report_file = OUT / f"baseline{suffix}.json"
    else:
        new, key, actual = replay(shader, data, baseline=False)
        errors = Counter()
        examples = []
        for i, (f, wanted, row) in enumerate(zip(data, reference, actual, strict=True)):
            got = exported(row)
            diff = {k: [v, got[k]] for k, v in wanted.items() if got[k] != v}
            if diff:
                errors[f.group] += 1
                if len(examples) < 20:
                    examples.append(dict(index=i, case=f.group, seed=f.seed, level=f.level, diff=diff))
        report.update(shader=new, candidate_key=key, failures=sum(errors.values()),
                      failed_groups=errors, first_errors=examples)
        report_file = OUT / f"report{suffix}.json"
        print(f"Candidate: {new}, {sum(errors.values())} failed frames", flush=True)
    report_file.write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    print(report_file)
    if report.get("failures"):
        raise AssertionError(report["first_errors"][:3])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--shader", type=Path)
    mode.add_argument("--reference-only", action="store_true")
    subset = parser.add_mutually_exclusive_group()
    subset.add_argument("--quick", action="store_true")
    subset.add_argument("--variants", action="store_true")
    args = parser.parse_args()
    run(args.shader, args.quick, args.variants)
