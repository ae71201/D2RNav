"""CPU reference for the legacy HD adapter and its 120-bit chroma channel.

Replay captured buffers against independent W3.1 outputs. Shader compilation,
texture sampling, occlusion and GPU timing belong to the graphics tests.
"""

from collections import Counter
import json
import struct
import unittest

if __package__:
    from . import catalog
else:
    import catalog


def xy(value):
    return value & 65535, value >> 16


def pin(x, y):
    return 1 + x + (y << 16)


def read_pin(level, slot, raw):
    if level == 102 and slot == 1 and raw == pin(124, 38):
        return pin(40, 65)
    return raw


def packet_words(frame, hero):
    level = frame[239]
    words = []
    for slot, raw in enumerate(frame[244:248]):
        value = read_pin(level, slot, raw)
        if value and not (slot == 3 and level in (76, 78, 92)):
            x, y = xy(value - 1)
            dx, dy = x - hero[0], y - hero[1]
            distance = max(abs(dx), abs(dy))
            if distance > 1022:
                dx, dy = round(dx * 1022 / distance), round(dy * 1022 / distance)
            value = (dx + 1023) | ((dy + 1023) << 11)
        words.append((value & 0x3fffff) | ((level >> (2 * slot) & 3) << 22))
    return words


def checksum(words, motion):
    factors = (0x9e3779b9, 0x85ebca6b, 0xc2b2ae35, 0x27d4eb2d)
    z = sum(a * b for a, b in zip(words, factors, strict=True)) & 0xffffffff
    z ^= z >> 16
    return (z ^ (z >> 12) ^ (motion * 0x895)) & 4095


def transmit(words, motion):
    # Resolve interleaves four lanes per bit, followed by the motion byte.
    stream = 9 | (checksum(words, motion) << 4) | (motion << 112)
    for lane, value in enumerate(words):
        for bit in range(24):
            stream |= ((value >> bit) & 1) << (16 + 4 * bit + lane)
    return [(.55, .006) if stream & (1 << i) else (.006, .55) for i in range(120)]


def receive(samples):
    for (r, b), sign in zip(samples[:4], (1, -1, -1, 1), strict=True):
        if sign * (r - b) / max(.04, r + b) < .135:
            return None
    bits = [r > b for r, b in samples]

    def unpack(values):
        return sum(bit << k for k, bit in enumerate(values))

    words = [unpack(bits[16+i:112:4]) for i in range(4)]
    level = sum((value >> 22) << (2 * lane) for lane, value in enumerate(words))
    motion = unpack(bits[112:120])
    if level in range(1, 137) and unpack(bits[4:16]) == checksum(words, motion):
        return level, words, motion
    return None


def expand(level, words, hero, labels, mask):
    """Return scene-local coordinates, keeping duplicate entrances distinct."""
    raw = [value & 0x3fffff for value in words]
    coords = [(hero[0] + (v & 2047) - 1023, hero[1] + (v >> 11) - 1023)
              if v else None for v in raw]
    if level in (76, 78):
        coords[3:] = [None, None]
        if coords[2]:
            x, y = coords[2]
            for k in range(2):
                cell = ((raw[3] >> (8 * k)) & 255) - 1
                if cell >= 0:
                    coords[3+k] = (x + 160 * (cell % 4 - 1),
                                   y + 160 * (cell // 4) - (960 if level == 76 else 0))
    elif level == 92:
        coords[3:] = [None, None]
        if raw[3] and coords[1]:
            x, y = coords[1]
            for k in range(2):
                sub = raw[3] >> (10 * k)
                coords[3+k] = (x + 30 * ((sub & 31) - 16), y + 30 * (((sub >> 5) & 31) - 16))
    elif level in (80, 81):
        coords.extend([None, None])
        if coords[2]:
            x, y = coords[2]
            coords[4:] = [(x + 60, y + (135 if level == 80 else 175)), (x, y + 320)]
    return [(tid, *point, bool(mask & (1 << slot)))
            for slot, (tid, point) in enumerate(zip(labels, coords, strict=True)) if tid and point]


def reference_pins(frame, act1):
    # These are W3.1 captures. T3 moved the second set of pins by one word.
    level = frame[239]
    labels = act1[level] if level <= 39 else frame[235] | (frame[228] << 32)
    mask = 0 if level <= 39 else frame[229]
    for slot, raw in enumerate(frame[244:248] + frame[224:228]):
        tid = (labels >> (8 * slot)) & 255
        if tid and raw:
            yield tid, *xy(raw - 1), bool(mask & (1 << slot))


class ReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _, cls.scenes = catalog.catalog()
        data = (catalog.HD / "timing/all.bin").read_bytes()
        cls.frames = list(struct.iter_unpack("<1024I", data))

    def test_legacy_mephisto_evidence_and_scope(self):
        seeds = set()
        for filename in ("all.json", "blind64.json", "blind72.json"):
            for seed, scenes in json.loads((catalog.W31 / filename).read_bytes()).items():
                seeds.add(seed)
                objects = [obj[:3] for obj in scenes["102"][5]]
                self.assertIn([242, 40, 65], objects)
                self.assertIn([332, 124, 38], objects)
        self.assertEqual(len(seeds), 80)
        old, corrected = pin(124, 38), pin(40, 65)
        self.assertEqual(read_pin(102, 1, old), corrected)
        for level, slot, raw in [(102, 0, old), (106, 1, old), (102, 1, 0),
                                 (102, 1, corrected), (102, 1, old + 1)]:
            self.assertEqual(read_pin(level, slot, raw), raw)

    def test_cross_version_routes(self):
        # Same independent reference used by WayfinderSeedT3/routes.py.
        deleted = set(json.loads((catalog.W31 / "changes.json").read_bytes())[0])
        w3 = json.loads((catalog.ARTIFACTS / "WayfinderW3/tested.json").read_bytes())
        expected = {(seed, lv): sorted((tid, x, y) for tid, x, y in points
                                      if f"{lv:03d}→{tid:03d}" not in deleted)
                    for seed, lv, _, points in w3}
        hd = json.loads((catalog.HD / "tested.json").read_bytes())
        self.assertEqual(len(hd), 64 * 97)
        self.assertEqual(len(expected), len(hd))
        corrections, true_tombs, gates = Counter(), {}, Counter()
        for seed, level, actual_level, points in hd:
            self.assertEqual(actual_level, level)
            scene = self.scenes[level - 1]
            visible = scene["display"]
            actual = []
            for tid, x, y in points:
                if tid not in visible:
                    continue
                raw = pin(x, y)
                adjusted = read_pin(level, visible.index(tid), raw)
                if adjusted != raw:
                    corrections[level, tid] += 1
                actual.append((tid, *xy(adjusted - 1)))
            wanted = expected.pop((seed, level))
            self.assertEqual(len(actual), len(wanted))
            for (tid, x, y), (target, u, v) in zip(sorted(actual), wanted):
                self.assertEqual(tid, target)
                # HD13 moved the fortress door and selects the lower of the two
                # middle seam cells. Do not restore the old midpoint in the UI.
                if 103 <= level <= 106 and 103 <= tid <= 106:
                    gates[level, tid] += 1
                    if min(level, tid) == 103:
                        self.assertEqual((x-u, y-v), (0, 26))
                    else:
                        self.assertIn((x-u, y-v), [(-20, 0), (0, -20)])
                else:
                    self.assertEqual((x, y), (u, v), (seed, level, tid))
            if 66 <= level <= 72:
                ids = sorted(t[0] for t in actual)
                self.assertIn(ids, ([46, 156], [46, 159]))
                if 159 in ids:
                    self.assertNotIn(seed, true_tombs)
                    true_tombs[seed] = level
        self.assertFalse(expected)
        self.assertEqual(corrections, {(102, 166): 64})
        self.assertEqual(gates, {(a, b): 64 for a in range(103, 107)
                                 for b in range(103, 107) if abs(a-b) == 1})
        self.assertEqual(len(true_tombs), 64)
        self.assertEqual(set(true_tombs.values()), set(range(66, 73)))

    def test_captured_chroma_roundtrip(self):
        reference = b"".join((catalog.W31 / name).read_bytes() for name in ("cases.bin", "visual.bin"))
        atlas = (catalog.T3 / "atlas.hlsli").read_text(encoding="ascii")
        act1 = catalog.uints(atlas, "targets", 40)
        self.assertEqual(len(self.frames), 136)
        before = retained = approximate = 0
        empty = []
        frames = zip(self.frames, struct.iter_unpack("<1024I", reference), strict=True)
        for level, (hd, w31) in enumerate(frames, 1):
            self.assertEqual((hd[236], hd[238], hd[239]), (0x4e415631, 1444183459, level))
            self.assertEqual((w31[236], w31[230], w31[239]), (hd[236], hd[238], level))
            px, py = xy(hd[228] or hd[242])
            ox, oy = xy(hd[240])
            hero = px - ox, py - oy
            words, motion = packet_words(hd, hero), hd[229] & 255
            packet = receive(transmit(words, motion))
            self.assertEqual(packet, (level, words, motion))
            scene = self.scenes[level - 1]
            old = catalog.expanded(level, scene["hdInput"])
            before += len(expand(level, packet[1], hero, old, 0))
            actual = expand(level, packet[1], hero, scene["display"], scene["approximateMask"])
            expected = list(reference_pins(w31, act1))
            # Keep the recorded HD exit. Its upstream position differs from
            # W3.1 on the sequential replay, but matches on fresh visits.
            if level == 106:
                expected.remove((107, 97, 102, False))
                self.assertEqual(hd[245], pin(52, 57))
                expected.append((107, 52, 57, False))
            # HD clamps the longest axis at 1022 before transmitting.
            if level == 110:
                expected.remove((109, 1200, 100, True))
                expected.append((109, 1092, 97, True))
            self.assertCountEqual(actual, expected, level)
            retained += len(actual)
            approximate += sum(t[3] for t in actual)
            if not actual:
                empty.append(level)
        self.assertEqual((before, retained, approximate), (289, 276, 40))
        self.assertEqual(empty, [73, 108, 131, 132, 133, 134, 135, 136])

    def test_motion_and_packet_rejection(self):
        # The 136 stationary captures have zero motion. Exercise both nibbles.
        words = packet_words(self.frames[5], (70, 70))
        for motion in range(256):
            self.assertEqual(receive(transmit(words, motion)), (6, words, motion))
        samples = transmit(words, 0x8f)
        for bit in range(120):
            damaged = samples.copy()
            damaged[bit] = damaged[bit][::-1]
            self.assertIsNone(receive(damaged), bit)
        self.assertIsNone(receive([(.5, .5)] * 120))
        for invalid in (0, 137, 253, 254, 255):
            bad = [((invalid >> (2 * k)) & 3) << 22 for k in range(4)]
            self.assertIsNone(receive(transmit(bad, 0)))


if __name__ == "__main__":
    unittest.main()
