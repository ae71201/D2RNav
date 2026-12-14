"""WF1 release captures, graphics replay bytes and the HD chroma protocol."""

import json
import unittest

if __package__:
    from . import frames, wire
else:
    import frames
    import wire


class FrameTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = frames.load()
        cls.primary = frames.primary(cls.rows)

    def test_gpu_buffers_and_order(self):
        extra = frames.extras(self.rows, self.primary)
        for name, indices in (("frames", self.primary), ("extra", [i for _, i in extra])):
            data = (frames.OUT / (name + ".bin")).read_bytes()
            self.assertEqual(len(data), 4096 * len(indices))
            for wanted, actual in zip(indices, frames.FRAME.iter_unpack(data), strict=True):
                self.assertEqual(actual, self.rows[wanted])
                self.assertFalse(any(actual[:216] + actual[256:]))
        self.assertEqual(len(extra), 68)
        self.assertEqual([self.rows[i][239] for i in self.primary], list(range(1, 137)))
        self.assertEqual([self.rows[i][239] for _, i in extra[:5]], [1, 40, 75, 103, 109])
        self.assertEqual([self.rows[i][236] & 3 for _, i in extra[5:8]], [0, 0, 1])

    def test_all_capture_and_fault_counts(self):
        summary = frames.audit(self.rows)
        published = json.loads((frames.OUT / "coverage.json").read_bytes())
        self.assertEqual(json.loads(json.dumps(summary)), published["audit"])
        self.assertEqual(summary["status"], {0: 47, 1: 2, 2: 1536, 3: 24664})
        self.assertEqual(summary["slotCounts"], [24192, 17710, 7346, 3432, 1990, 1052, 0, 0])
        self.assertEqual(summary["offsetXY"], [[-782, 1100], [-897, 916]])
        self.assertEqual(summary["activeTargets"], 55722)
        self.assertEqual(summary["sparseFrames"], 666)
        self.assertEqual(summary["duplicateLabelFrames"], 2371)
        errors = summary["wire"]["singleBitErrors"]
        self.assertEqual(errors["distinctPackets"], 9563)
        self.assertEqual(sum(errors["weightedFlips"].values()), 24664 * 240)
        self.assertEqual(errors["accepted"]["unusedTargets"], 3398160)
        self.assertEqual(sum(errors["accepted"].values()), 3398160)

    def test_golden_wire_bytes(self):
        # Each hexadecimal byte is serialized LSB first. These vectors cover
        # metadata parity, the high row, sparse slots and signed offsets.
        self.assertEqual(wire.checksum(0x78563412, [0x123456] * 8), 0xc8b)
        for area, hex_data in [
            (6, "890f060f00000008809eb77bba1793bde887"),
            (59, "f9283b020000000000b2a780"),
            (80, "a986503f24000a888778787e64c879283882a0388264c88d"),
            (110, "b97a6e0303004c0c809cc77e"),
        ]:
            row = self.rows[self.primary[area-1]]
            raw = bytes.fromhex(hex_data).ljust(30, b"\0")
            expected = bytes((v >> j) & 1 for v in raw for j in range(8))
            self.assertEqual(wire.encode(row), expected)
            self.assertEqual(wire.encode(frames.FRAME.pack(*row)), expected)
            self.assertEqual(wire.decode(expected)["area"], area)
        self.assertEqual(wire.decode(expected)["targets"][0], (109, 1100, 0))

    def test_holes_and_corruption(self):
        # Regressions for collisions in earlier folded-checksum versions.
        for area, bit in ((34, 25), (44, 26), (40, 125), (80, 147), (81, 125)):
            bits = bytearray(wire.encode(self.rows[self.primary[area-1]]))
            bits[bit] ^= 1
            self.assertIsNone(wire.decode(bits))
        row = next(r for r in self.rows if r[239] == 78 and frames.mask(r) == 0x17)
        bits = bytearray(wire.encode(row))
        expected = wire.decode(bits)
        self.assertIsNone(expected["targets"][3])
        self.assertEqual(expected["targets"][4][0], 77)
        self.assertIsNone(wire.decode(bits[:120]))
        bits[120:144] = bytes([1]) * 24
        self.assertEqual(wire.decode(bits), expected)
        for invalid in (b"", bytes(119), bytes(240), bytes([2]) * 240):
            self.assertIsNone(wire.decode(invalid))

    def test_signed_range_and_invalid_states(self):
        row = list(self.rows[self.primary[0]])
        row[228] = 2048 | (2048 << 16)
        row[240] = 0
        row[244] = 4095 << 16
        # A real target may have x or y equal to zero. Use the mask.
        self.assertEqual(wire.decode(wire.encode(row))["targets"][0], (2, -2048, 2047))
        row[244] = 4096 << 16
        self.assertEqual(wire.encode(row), bytes(240))
        row[244] = 0
        self.assertEqual(wire.decode(wire.encode(row))["targets"][0], (2, -2048, -2048))
        for state in (0, 1, 2, 0x4e415631):
            row[236] = frames.VERSION + state if state <= 2 else state
            self.assertEqual(wire.encode(row), bytes(240))


if __name__ == "__main__":
    unittest.main()
