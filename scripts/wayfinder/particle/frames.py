"""Independent CPU conversion to the old renderer's input, for pixel comparison."""

from dataclasses import dataclass
from struct import Struct


FRAME = Struct("<1024I")
VERSION = 0x57460100
TOWNS = {1, 40, 75, 103, 109}
EMPTY = {73, 108, *range(131, 137)}
RESERVED = (0, 137, 138, 139, 146, 147, 148, 149, 163, 167, 168, 169, 170, 171, 172, 255)


@dataclass
class Case:
    name: str
    data: bytes
    reference: bytes
    count: int


def compare(name, words, hidden=False):
    # In the test shader only, select T3's dynamic label path for every field.
    # This lets the original, unmodified T3 renderer be the visual reference
    # even for act 1. Its coordinates used +1 and its two banks were disjoint.
    old = [0] * 1024
    old[248] = 0x53445431
    old[230] = words[217]
    old[231] = words[217] ^ 0x574f524c
    old[236] = 0x4e415631
    old[239] = 1 if hidden else 80
    old[240] = words[240]
    old[242] = words[227]
    old[243] = 5
    count = 0
    if not hidden:
        for slot in range(8):
            if words[225] & (1 << (8 + slot)):
                tid = words[252 + slot // 4] >> (8 * (slot % 4)) & 255
                if tid in RESERVED or tid > 172:
                    raise ValueError(f"Invalid reference label in {name}, slot {slot}")
                old[235 if count < 4 else 229] |= tid << (8 * (count % 4))
                old[(244 if count < 4 else 221) + count] = words[244 + slot] + 1
                if words[225] & (1 << (16 + slot)):
                    old[232] |= 1 << count
                count += 1
        if not count:
            raise ValueError(f"Expected targets in {name}")
    return Case(name, FRAME.pack(*words), FRAME.pack(*old), count)


def cases(data, extra):
    rows = list(FRAME.iter_unpack(data))
    if len(rows) != 136:
        raise ValueError("Expected 136 core captures")
    for level, row in enumerate(rows, 1):
        if row[239] != level or row[236] != VERSION + (2 if level in EMPTY else 3):
            raise ValueError(f"Unexpected state at level {level}")
        yield compare(f"area{level}", row, level in TOWNS or level in EMPTY)

    for i, row in enumerate(FRAME.iter_unpack(extra)):
        if row[236] & ~3 != VERSION:
            raise ValueError(f"Wrong contract in extra capture {i}")
        yield compare(f"extra{i}", row, row[239] in TOWNS or row[236] != VERSION + 3)

    # Exercise noncontiguous masks independently from the primary map seed.
    # Slot 7 is at local (0,0); inputs 227 and 228 intentionally disagree.
    sample = list(rows[79])
    sample[217] = 0
    sample[227] = sample[240]
    sample[228] = sample[240] + 0x130017
    sample[229] = 0x78
    sample[244:252] = [0x10001, 0x20002, 0x310032, 0x40011, 0x50088, 0xb0007, 0xe000a, 0]
    sample[252:254] = [0x83272666, 0xa65c5c14]
    for valid in (2, 6, 0x17, 0x80, 0x81, 0xe6, 0xff):
        sample[225] = 3 | valid << 8 | (valid & 0x62) << 16
        yield compare(f"mask{valid}", sample)
    for slot, value in [(236, 0), (236, VERSION), (236, VERSION+1), (236, VERSION+2),
                        (236, VERSION+7), (236, 0x4e415631), (239, 0), (239, 137),
                        (225, 3), (225, 0x020103)]:
        damaged = sample.copy()
        damaged[slot] = value
        yield compare(f"invalid_{slot}_{value}", damaged, True)
    for tid in RESERVED:
        damaged = sample.copy()
        damaged[225] = 3 | (1 << 15)
        damaged[253] = tid << 24
        yield compare(f"reserved_{tid}", damaged, True)
