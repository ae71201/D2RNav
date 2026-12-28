"""Exercise the exact packed walking tables without a GPU or local game data."""
from pathlib import Path
from hashlib import sha256
import re
import struct
import unittest


SOURCE = Path(__file__).resolve().parents[2] / "scripts/wayfinder/core/map/walk_portal_data.hlsli"
TEXT = SOURCE.read_text(encoding="utf8")
TABLES = {name: tuple(int(v, 16) for v in re.findall(r"0x([0-9a-f]+)u", body))
          for name, body in re.findall(r"uint portal(\w+)\[\d+\]=\{([^}]+)", TEXT)}
PALACE = int(re.search(r"PORTAL_PALACE=(\d+)u", TEXT)[1])


def room(preset, file=0):
    return ((TABLES["Preset"][preset // 3] >> (10 * (preset % 3))) & 1023) + file


def half(name, i):
    return TABLES[name][i // 2] >> (16 * (i % 2)) & 65535


def decode(kind):
    pos = half("Room", kind)
    if not pos:
        return []

    def byte():
        nonlocal pos
        word, lane = divmod(pos, 4)
        if word >= len(TABLES["Box"]) - 1:
            raise ValueError("Passage reads into guard word")
        pos += 1
        return TABLES["Box"][word] >> (8 * lane) & 255

    header = byte()

    def axis():
        code = byte()
        if code < 64:
            return (code << 8) | byte()
        return half("Span", (header >> 6) * 192 + code - 64)

    result = []
    for _ in range((header & 63) + 1):
        x, y = axis(), axis()
        result.append((x & 127, y & 127, x >> 7, y >> 7))
    return result


def contains(box, p):
    return box[0] <= p[0] <= box[2] and box[1] <= p[1] <= box[3]


def connected(boxes, start, end):
    todo = [r for r in boxes if contains(r, start)]
    seen = set(todo)
    for x, y, u, v in todo:
        if contains((x, y, u, v), end):
            return True
        for r in boxes:
            if r not in seen and r[0] <= u and r[1] <= v and x <= r[2] and y <= r[3]:
                seen.add(r)
                todo.append(r)
    return False


class WalkingPortals(unittest.TestCase):
    def test_range_and_storage(self):
        self.assertEqual(set(TABLES), {"Preset", "Room", "Span", "Box"})
        self.assertLessEqual(PALACE - 1, 1023)
        self.assertEqual(len(TABLES["Room"]), (PALACE + 34) // 2)
        self.assertEqual(len(TABLES["Span"]), 3 * 192 // 2)
        self.assertEqual(decode(0), [])
        for name, data in TABLES.items():
            self.assertIn(f"portal{name}Count={len(data)}u", TEXT)
        self.assertLessEqual(sum(map(len, TABLES.values())) * 4, 36 * 1024)
        self.assertEqual(TABLES["Box"][-1], 0)
        for kind in range(1, PALACE + 33):
            rects = decode(kind)
            self.assertTrue(0 < len(rects) <= 64)
            for x, y, u, v in rects:
                self.assertTrue(0 <= x <= u < 120 and 0 <= y <= v < 120)

    def test_release_geometry_and_order(self):
        # Fingerprints of 4.5.0's decoded data, independent of storage.
        # The order breaks ties in the GPU's nearest-node selections.
        presets = b"".join(struct.pack("<I", x) for x in TABLES["Preset"])
        self.assertEqual(sha256(presets).hexdigest(),
                         "3e2ba01432a63f1c9cf60686a348cc9567cd1fc9983e078395a4a9afe5d03deb")
        data = bytearray()
        for kind in range(PALACE + 33):
            row = decode(kind)
            data.append(len(row))
            for rect in row:
                data.extend(rect)
        self.assertEqual(sha256(data).hexdigest(),
                         "e2bcf1915da7ef6ffb3bcac4c8df8e4f66bcd856aad6376b340aba5d2f75da2a")

    def test_durance_two_interior_walls_and_wrong_turn(self):
        wp = decode(room(793))
        self.assertTrue(connected(wp, (24, 24), (59, 30)))
        self.assertTrue(any(contains(b, (37, 26)) for b in wp))
        seen = decode(room(764, 1))
        self.assertTrue(connected(seen, (0, 30), (30, 0)))
        self.assertTrue(connected(seen, (0, 30), (59, 30)))
        self.assertTrue(connected(seen, (48, 38), (31, 0)))
        self.assertTrue(connected(seen, (27, 34), (27, 36)))
        for gate in ((10, 42), (50, 42), (27, 35)):
            self.assertTrue(any(contains(b, gate) for b in seen))
        self.assertFalse(any(contains(b, (10, 30)) for b in seen))
        self.assertNotEqual(seen, decode(room(764)))

    def test_crypt_and_catacombs(self):
        for preset, start, end, gate in (
            (113, (0, 20), (20, 39), (10, 20)),
            (267, (59, 20), (20, 0), (20, 10)),
        ):
            boxes = decode(room(preset))
            self.assertTrue(connected(boxes, start, end))
            self.assertTrue(connected(boxes, end, start))
            self.assertTrue(any(contains(b, gate) for b in boxes))
        stairs = decode(room(290))
        self.assertFalse(any(contains(r, (x, 36)) for x in range(25, 30) for r in stairs))

    def test_two_lanes_can_lead_to_disconnected_parts_of_a_room(self):
        # The wall just past the stairs in Hell layout 49122.
        west = decode(room(270, 3))
        self.assertFalse(any(contains(r, (20, 50)) for r in west))
        self.assertTrue(any(contains(r, (40, 50)) for r in west))
        self.assertFalse(connected(west, (20, 54), (20, 44)))
        self.assertTrue(connected(west, (20, 44), (40, 54)))

    def test_second_crossings_are_real_floor(self):
        ice = decode(room(1008))
        self.assertTrue(any(contains(r, (79, 62)) for r in ice))
        self.assertFalse(any(contains(r, (79, 53)) for r in ice))
        palace = decode(PALACE + 7)
        self.assertTrue(connected(palace, (62, 0), (62, 58)))
        self.assertFalse(connected(palace, (40, 0), (62, 58)))

    def test_contact_and_diagonal_safety(self):
        from tools.pixel.walk_channels import line, nearest
        self.assertEqual(set(line(0, 0, 1, 1, 10)), {1, 10, 11})
        self.assertEqual(nearest([(0, 1, 1, 3), (3, 2, 3, 5)], 2, 2), (1, 2))

    def test_packed_offsets_and_deduplicated_shapes(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from tools.pixel.walk_channels import pack
        rooms = [SimpleNamespace(preset=53, file=i) for i in range(3)]
        small = [(0, 11, 63, 29)]
        large = [(17, 21, 119, 32), (22, 7, 80, 70)]
        tables = pack(rooms, 4, [(small,), (large,), (small,)])
        with patch.dict(TABLES, tables, clear=True):
            self.assertEqual(half("Room", 1), half("Room", 3))
            self.assertEqual(decode(room(53)), small)
            self.assertEqual(decode(room(53, 1)), large)
            self.assertEqual(decode(room(53, 2)), small)

    def test_literal_spans_and_full_room(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from tools.pixel.walk_channels import pack
        rooms = [SimpleNamespace(preset=53, file=i) for i in range(4)]
        rows = [[(x, x, 100 + i, 110 + i) for x in range(64)] for i in range(4)]
        with patch.dict(TABLES, pack(rooms, 5, [(r,) for r in rows]), clear=True):
            for i, rects in enumerate(rows):
                self.assertEqual(decode(room(53, i)), rects)

    def test_shared_approaches_do_not_join_across_a_wall(self):
        from types import SimpleNamespace
        from tools.pixel.walk_channels import plan
        grid = bytearray([1] * 60**2)
        for y in range(60):
            grid[60*y + 30] = 0
        sample = SimpleNamespace(width=60, height=60, preset=270, file=3,
                                 tangent=(20, 20), landing=(-1, -1), grid=grid)
        boxes, _, _, blocked, _ = plan(sample)
        self.assertFalse(blocked)
        self.assertFalse(connected(boxes, (20, 0), (40, 59)))
        self.assertTrue(connected(boxes, (20, 0), (20, 59)))
        self.assertTrue(connected(boxes, (40, 0), (40, 59)))
