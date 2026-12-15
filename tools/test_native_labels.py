"""Check release translations, edge line breaks and panel width bounds."""
import unittest

import nav
from nav_edge_text import line_breaks
from scripts.wayfinder.core.captions import labels, read_table
from tools.display import adaptive


class ReleaseNames(unittest.TestCase):
    def test_languages(self):
        default = labels()
        for lang in ("sgCN", "enUS", "koKR"):
            folder = "config" if lang == "sgCN" else "tools/display"
            table = read_table(nav.ROOT / folder / "locales" / (lang + ".json"))
            self.assertEqual(set(table), {i for i, text in enumerate(default) if text})
            names = [table.get(i, "") for i in range(len(default))]
            if lang == "sgCN":
                self.assertEqual(names, default)
            font = "malgun" if lang == "koKR" else "yahei"
            edge = dict(font=font, fontSize=16)
            _, _, glyphs, layout = adaptive._measure(names, edge, "edge")
            breaks = list(line_breaks(names, edge))
            self.assertEqual(len(breaks), len(names))
            for i, (width, letters) in enumerate(layout):
                with self.subTest(lang=lang, id=i):
                    end, start = breaks[i]
                    if width <= 94:
                        self.assertEqual((end, start), (0, 0))
                        continue
                    visible = [j for j, c in enumerate(names[i]) if glyphs[c].ink]
                    k = next(j for j, letter in enumerate(letters) if letter[0] == start)
                    self.assertGreater(k, 0)
                    x, _, char = letters[k-1]
                    self.assertEqual(x + glyphs[char].width, end)
                    self.assertLessEqual(end, start)
                    if lang == "enUS" and " " in names[i]:
                        self.assertGreater(visible[k] - visible[k-1], 1)
            panel = dict(font=font, fontSize=19, mode="head")
            self.assertLess(max(adaptive.widths(names, panel)), adaptive.MAX_WIDTH)


if __name__ == "__main__":
    unittest.main()
