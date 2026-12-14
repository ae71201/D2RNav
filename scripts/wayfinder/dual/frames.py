"""Export only verified WF1 bin tails to independent graphics replay buffers."""

from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
from struct import Struct

if __package__:
    from . import wire
else:
    import wire


ART = Path(__file__).resolve().parents[3] / "artifacts"
OUT = ART / "WayfinderDual2"
KERNEL = "f90e5e2a67ce0379d5d62a036b363986e20e75ac401c590cb19ca61039b4f23a"
SOURCE = ART / "WayfinderCompat/runtime/release" / KERNEL[:16]
NVIDIA = SOURCE / "nvidia-full-variants-release"
TAIL = Struct("<40I")
FRAME = Struct("<1024I")
VERSION = 0x57460100
WALK = {59, 73, 76, 78, 80, 81, 92, 102, 106, 108, 110, 131, 136}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load():
    report = json.loads((NVIDIA / "report.json").read_bytes())
    data = (NVIDIA / "release.bin").read_bytes()
    require(report["sha256"]["release"] == KERNEL and not report["failures"], "Unverified kernel")
    require(len(data) == report["checks"] * TAIL.size == 26249 * 160, "Incomplete GPU capture")
    # The source row offsets below refer to this exact chronology.
    require(sha256(data).hexdigest() == "1e19d32ab816fb59cf5ddbd89344e351c0e7b6a3daaa0ab081b42df74dd96621",
            "Unexpected capture sequence")
    intel = SOURCE / "intel-full-variants-release"
    gpu = json.loads((intel / "report.json").read_bytes())
    require(gpu["sha256"]["release"] == KERNEL and not gpu["failures"] and
            data == (intel / "release.bin").read_bytes(), "Differences across GPU captures")
    # The first 594 frames are benchmark inputs. The following two suites
    # were independently captured by the core tests on the same release.
    start = (report["rounds"] + report["warm"]) * 22 * TAIL.size
    root = ART / "WayfinderCore/tests"
    for suite in ("report.json", "report-variants.json"):
        record = json.loads((root / suite).read_bytes())
        require(record["shader"] == KERNEL and not record["failures"], f"Unverified {suite}")
        end = start + record["frames"] * TAIL.size
        actual = (root / f"candidate-{record['candidate_key']}.bin").read_bytes()
        require(data[start:end] == actual, f"Different capture in {suite}")
        start = end
    require(start == len(data), "Unaccounted frames")
    return [(0,) * 216 + words + (0,) * 768 for words in TAIL.iter_unpack(data)]


def primary(rows):
    # First complete training sequence: exclude the camp reset before level 40
    # and keep each stationary sample before its optional sub-tile move.
    indices = []
    index = 971
    for level in range(1, 137):
        if level == 40:
            index += 1
        row = rows[index]
        require(row[239] == level and row[217] == 1444183459 and
                row[236] in (VERSION + 2, VERSION + 3), f"Unexpected training frame {level}")
        indices.append(index)
        index += 1 + int(level in WALK)
    return indices


def export(path, rows, indices):
    data = b"".join(FRAME.pack(*rows[i]) for i in indices)
    if not path.is_file() or path.read_bytes() != data:
        path.write_bytes(data)


def mask(row):
    return row[225] >> 8 & 255


def approx(row):
    return row[225] >> 16 & 255


def ids(row):
    return list((row[252] | row[253] << 32).to_bytes(8, "little"))


def extras(rows, selected):
    # IDs are zero-based positions in the verified release capture.
    cases = [(f"town-A{act}", 3 * (act - 1)) for act in range(1, 6)]
    cases.extend([
        ("no-signal", 594), ("unseeded", 595), ("seeded-no-fix", 952),
        ("waypoint", 944), ("stairs", 945), ("marker-lost", 946),
        ("boundary", 947), ("late-marker", 948), ("new-boundary", 949),
        ("enter-6", 15), ("walk-6-1", 16), ("walk-6-2", 17),
        ("walk-6-3", 18), ("walk-6-4", 19), ("enter-80", 20), ("walk-80", 21),
        ("valid-zero-seed", 676), ("located-empty", selected[72]),
    ])
    for lv in (40, 47, 50, 51, 52, 53, 54, 80, 81, 92):
        cases.append((f"duplicate-{lv}", selected[lv-1]))
    for lv in sorted(WALK):
        cases.append((f"fraction-{lv}", selected[lv-1]+1))
    # Every sparse or conditional slot pattern gets its own sample, including
    # the two mutually exclusive tomb outcomes and jungle slot 4 without 3.
    for lv in (59, *range(66, 73), 76, 77, 78):
        variants = {}
        for i, row in enumerate(rows):
            if row[239] == lv:
                variants.setdefault(mask(row), i)
        for valid, i in sorted(variants.items()):
            cases.append((f"slots-{lv}-{valid:02x}", i))
    return cases


def describe(rows, cases):
    result = []
    for index, (name, source) in enumerate(cases):
        r = rows[source]
        result.append(dict(index=index, name=name, source=source, level=r[239],
                           state=r[236] & 3, seed=r[217], validMask=mask(r),
                           approximateMask=approx(r), labels=ids(r),
                           count=mask(r).bit_count(), motion=r[229]))
    return result


def xy(value):
    return value & 65535, value >> 16


def signed4(n):
    return ((n & 15) ^ 8) - 8


def axis_ranges(pairs):
    return [[min(values), max(values)] for values in zip(*pairs)]


def bit_errors(packets):
    """Exercise every bit of each distinct packet; weight results by frame count."""
    checked, accepted = Counter(), Counter()
    examples = []
    for packet, count in packets.items():
        value = sum(bit << index for index, bit in enumerate(packet))
        valid = value >> 24 & 255
        for bit in range(240):
            if bit < 16:
                group = "headerAndChecksum"
            elif 24 <= bit < 32:
                group = "validMask"
            elif bit < 48:
                group = "otherMetadata"
            elif valid & (1 << ((bit - 48) // 24)):
                group = "activeTargets"
            else:
                group = "unusedTargets"
            checked[group] += count
            got = wire.decode_packed(value ^ (1 << bit))
            if got is not None:
                accepted[group] += count
                if group != "unusedTargets" and len(examples) < 10:
                    examples.append(dict(level=value >> 16 & 255, mask=valid, bit=bit, count=count))
    require(accepted["unusedTargets"] == checked["unusedTargets"], "Decoder used inactive slots")
    require(not examples, f"Single-bit corruption accepted: {examples}")
    return {"distinctPackets": len(packets), "weightedFlips": checked,
            "accepted": {k: accepted[k] for k in checked}, "examples": examples}


def audit(rows):
    """Check the three-slot low row, the optional high row and the old HD13 limits."""
    states, counts, slots = Counter(), Counter(), Counter()
    sparse, duplicate, needs_high, old_limit, motion = (Counter() for _ in range(5))
    levels, offsets, history = defaultdict(list), defaultdict(list), defaultdict(Counter)
    active, estimated = Counter(), Counter()
    packets = Counter()
    duplicate_ids = defaultdict(set)
    edge_low = edge_high = zero_pairs = 0
    # Range of the visual vector in units of 1/16 subtile, including the
    # signed motion nibbles. Keep integers for exact comparisons.
    fractional = []
    for n, row in enumerate(rows):
        status = row[236] - VERSION
        lv, valid, flags = row[239], mask(row), approx(row)
        require(status in range(4) and (status == 3) == bool(valid), f"Invalid status at {n}")
        require((1 <= lv <= 136) == (status >= 2) and lv <= 136, f"Invalid area at {n}")
        require(not (flags & ~valid) and row[229] < 256, f"Invalid flags at {n}")
        states[status] += 1
        counts[valid.bit_count()] += 1
        levels[lv].append(n)
        history[lv][valid, flags] += 1
        motion[row[229]] += 1
        packet = wire.encode(row)
        if status != 3:
            require(packet == wire.EMPTY and not any(row[244:254]), f"Stale publication at {n}")
            continue
        packets[packet] += 1
        high = bool(valid & 0xf8)
        if high:
            needs_high[lv] += 1
            require(wire.decode(packet[:120]) is None, f"Missing second row accepted at {n}")
        else:
            require(not any(packet[120:]), f"Unexpected second row at {n}")
        if valid & (valid + 1):
            sparse[lv] += 1
        labels = ids(row)
        repeated = {id_ for id_, count in Counter(labels).items() if id_ and count > 1}
        if repeated:
            duplicate[lv] += 1
            duplicate_ids[lv].update(repeated)
        ox, oy = xy(row[240])
        width, height = xy(row[241])
        px, py = xy(row[228])
        mx, my = signed4(row[229]), signed4(row[229] >> 4)
        expected = [None] * 8
        seen = set()
        for i, label in enumerate(labels):
            if not valid & (1 << i):
                require(not label and not row[244+i], f"Uncleared slot {i} at {n}")
                continue
            slots[i] += 1
            x, y = xy(row[244+i])
            require(label and label == wire.LABELS[lv][i], f"Label mismatch at {n}/{i}")
            require(x <= width and y <= height, f"Out of bounds at {n}/{i}")
            require((x, y) not in seen, f"Overlapping exits at {n}/{i}")
            seen.add((x, y))
            zero_pairs += int(x == y == 0)
            edge_low += int(x == 0 or y == 0)
            edge_high += int(x == width or y == height)
            dx, dy = x + ox - px, y + oy - py
            offsets[lv].append((dx, dy))
            fractional.append((dx * 16 - mx, dy * 16 - my))
            if max(abs(dx), abs(dy)) > 1022:
                old_limit[lv, i, label, dx, dy] += 1
            active[lv, i] += 1
            estimated[lv, i] += (flags >> i) & 1
            expected[i] = (label, dx, dy)
        decoded = wire.decode(packet if high else packet[:120])
        require(decoded == dict(area=lv, valid=valid, approx=flags, motion=row[229],
                                targets=expected), f"Packet mismatch at {n}")
    require(set(levels) == set(range(137)), "Incomplete level coverage")
    scenes = []
    for lv in range(1, 137):
        records = [rows[i] for i in levels[lv]]
        scenes.append(dict(level=lv, frames=len(records), seeds=len({r[217] for r in records}),
                           masks=[dict(valid=m, approx=a, frames=c)
                                  for (m, a), c in sorted(history[lv].items())],
                           slots=[dict(index=i, label=label, valid=active[lv, i], approx=estimated[lv, i])
                                  for i, label in enumerate(wire.LABELS[lv]) if label],
                           sparseFrames=sparse[lv], repeatedIDs=sorted(duplicate_ids[lv]),
                           duplicateLabelFrames=duplicate[lv], extendedFrames=needs_high[lv],
                           spanXY=axis_ranges(xy(r[241]) for r in records),
                           offsetXY=axis_ranges(offsets[lv])))
    return dict(
        records=len(rows), levels=len(scenes), status=states, countHistogram=counts,
        validSeeds=len({r[217] for r in rows if r[236] > VERSION}),
        validZeroSeedFrames=sum(r[217] == 0 and r[236] > VERSION for r in rows),
        activeTargets=sum(active.values()), approximateTargets=sum(estimated.values()),
        slotCounts=[slots[i] for i in range(8)], sparseFrames=sum(sparse.values()),
        duplicateLabelFrames=sum(duplicate.values()), targetsAtOrigin=zero_pairs,
        targetsOnLowEdge=edge_low, targetsOnHighEdge=edge_high, motionBytes=motion,
        offsetXY=axis_ranges(p for group in offsets.values() for p in group),
        offsetXY16=axis_ranges(fractional),
        legacyHD13=dict(beyond1022=[dict(level=l, slot=i, label=t, dx=x, dy=y, count=c)
                                    for (l, i, t, x, y), c in sorted(old_limit.items())],
                        moreThanFourTargets=sum(c for k, c in counts.items() if k > 4),
                        specialExpansionFrames=sum(len(levels[i]) for i in (76, 78, 80, 81, 92))),
        wire=dict(silent=len(rows)-states[3], firstOnly=states[3]-sum(needs_high.values()),
                  extended=sum(needs_high.values()), exactRoundTrips=states[3],
                  truncatedRejected=sum(needs_high.values()), levelsWithExtension=sorted(needs_high),
                  singleBitErrors=bit_errors(packets)),
        scenes=scenes)


def main():
    rows = load()
    OUT.mkdir(parents=True, exist_ok=True)
    selected = primary(rows)
    export(OUT / "frames.bin", rows, selected)
    extra = extras(rows, selected)
    export(OUT / "extra.bin", rows, [i for _, i in extra])
    report = {"kernel": KERNEL, "captureSHA256": sha256((NVIDIA / "release.bin").read_bytes()).hexdigest(),
              "layout": "4096 bytes, little-endian uint32, bin 0 words 216..255, zero elsewhere",
              "verifiedCaptures": ["RTX 3070", "UHD 770", "core tests"],
              "frames": describe(rows, [(str(lv), i) for lv, i in enumerate(selected, 1)]),
              "extra": describe(rows, extra)}
    report["audit"] = audit(rows)
    (OUT / "coverage.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("Main frames", len(selected), "states", Counter(rows[i][236] & 3 for i in selected))
    print("Extra frames", len(extra))


if __name__ == "__main__":
    main()
