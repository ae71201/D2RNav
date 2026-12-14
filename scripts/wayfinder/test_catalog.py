"""Offline checks for HD's display-only projection of the T3 catalog."""

from collections import Counter
import json
import re
import unittest

if __package__:
    from . import catalog
else:
    import catalog


class CatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.names, cls.scenes = catalog.catalog()
        hlsl = catalog.labels_hlsl(cls.scenes)
        cls.words = catalog.uints(hlsl, "targets", 137)
        cls.masks = catalog.uints(hlsl, "approximateByFour", 35)

    def slots(self, level):
        return list(self.words[level].to_bytes(4, "little"))

    def mask(self, level):
        return (self.masks[level >> 2] >> (8 * (level & 3))) & 255

    def test_all_routes_and_multiplicities(self):
        reference = json.loads((catalog.W31 / "directions.json").read_bytes())
        self.assertEqual((len(reference), len(self.names)), (136, 173))
        self.assertEqual((self.words[0], self.mask(0)), (0, 0))
        count = approximate = 0
        for level, scene in enumerate(reference, 1):
            with self.subTest(level=level):
                slots = self.slots(level)
                # Decode from the first four packed IDs using HD compose's rules.
                if level in (76, 78):
                    slots[3:] = [77, 78] if level == 76 else [76, 77]
                elif level == 92:
                    slots[3:] = [80, 80]
                elif level in (80, 81):
                    slots.extend([92, level - 1])
                mask = self.mask(level)
                actual = Counter(
                    (tid, self.names[tid], bool(mask & (1 << i)))
                    for i, tid in enumerate(slots) if tid
                )
                expected = Counter((t["tid"], t["label"], t["approx"]) for t in scene["targets"])
                self.assertEqual(actual, expected)
                self.assertEqual(slots, self.scenes[level - 1]["display"])
                count += actual.total()
                approximate += mask.bit_count()
        self.assertEqual((count, approximate), (283, 40))

    def test_first_act_preserves_coordinates(self):
        atlas = (catalog.T3 / "atlas.hlsli").read_text(encoding="ascii")
        self.assertEqual(self.words[:40], catalog.uints(atlas, "targets", 40))
        for level, slot, tid, text in [
            (4, 1, 140, "石阵"), (17, 2, 141, "血鸦"), (25, 1, 142, "女伯爵"),
            (37, 1, 143, "安达莉尔"), (38, 0, 144, "怀特"), (39, 0, 145, "母牛之王"),
        ]:
            self.assertEqual((self.slots(level)[slot], self.names[tid]), (tid, text))

    def test_suppression_does_not_repack(self):
        self.assertEqual(self.slots(46), [162, 0, 0, 0])
        self.assertEqual(self.slots(59), [0, 55, 0, 0])
        self.assertEqual([i for i, w in enumerate(self.words) if i and not w],
                         [73, 108, 131, 132, 133, 134, 135, 136])
        self.assertEqual(self.slots(65)[0], 44)
        self.assertEqual(self.slots(125)[0], 156)

    def test_tomb_variants_remain_separate(self):
        for level in range(66, 73):
            slots = self.slots(level)
            self.assertEqual(slots, [159, 46, 156, 0] if level == 70 else [156, 46, 159, 0])
            for true_tomb in (False, True):
                present = [True, True, True, False]
                present[slots.index(156 if true_tomb else 159)] = False
                self.assertCountEqual([t for i, t in enumerate(slots) if present[i]],
                                      [46, 159 if true_tomb else 156])

    def test_expanded_slot_masks(self):
        for level, expected in [(76, 0x1c), (78, 0x1c), (80, 0x24), (81, 0x24), (92, 0)]:
            self.assertEqual(self.mask(level), expected)

    def test_hd_font_rows(self):
        def rows(source):
            return re.findall(r"uint4\(([^)]+)\)", source)

        original = rows((catalog.HD / "font.hlsli").read_text(encoding="ascii"))
        previous_names = json.loads((catalog.HD / "names.json").read_bytes())
        actual = rows(catalog.font_hlsl(self.names))
        self.assertEqual(len(actual), 173 * 18)
        for i, name in enumerate(self.names):
            glyph = actual[18*i:18*i+18]
            self.assertEqual(any(word != "0u,0u,0u,0u" for word in glyph), bool(name))
            if name in previous_names:
                j = previous_names.index(name)
                self.assertEqual(glyph, original[18*j:18*j+18], name)

    def test_only_navigation_glyphs(self):
        source = (catalog.T3 / "atlas.hlsli").read_text(encoding="ascii")
        compact = catalog.particle_atlas()
        old = catalog.uints(source, "wordsById", 173)
        new = catalog.uints(compact, "wordsById", 173)
        widths = catalog.uints(compact, "widths", 173)
        for idx in (0, 146, 147, 148, 149):
            self.assertEqual((self.names[idx], new[idx], widths[idx]), ("", 0, 0))
        before, after = [re.findall(r"uint4\([^)]+\)", text) for text in (source, compact)]
        self.assertLess(len(after), len(before))
        for idx, name in enumerate(self.names):
            self.assertEqual(widths[idx], len(name))
            if name:
                for a, b in zip(old[idx].to_bytes(4, "little"), new[idx].to_bytes(4, "little")):
                    self.assertEqual(before[a*10:a*10+10], after[b*10:b*10+10])


if __name__ == "__main__":
    unittest.main()
