"""Read back variable-width Head / Feet plates, including very crowded rows."""
from itertools import groupby
import math
import unittest

import adaptive
import compiler
import exporter
import render
import styles
from test_panel import difference, HD


def runs(projection):
    result = []
    start = 0
    for active, pixels in groupby(projection):
        stop = start + len(list(pixels))
        if active:
            result.append((start, stop))
        start = stop
    return result


def read_plates(image):
    """Recover physical cell bounds from continuous runs of opaque paper."""
    mask = difference(image)
    for top, bottom in runs(mask.getprojection()[1]):
        band = mask.crop((0, top, mask.width, bottom))
        yield [(x, top, z, bottom) for x, z in runs(band.getprojection()[0])]


def profile(mode, **kwargs):
    return styles.defaults(mode) | dict(backgroundAlpha=100, corners="square") | kwargs


class AdaptivePanelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.addClassCleanup(render.close)

    def test_english_and_mixed(self):
        english = {"168":"Diablo", "20":"Forgotten Tower", "94":"Ruined Temple",
                   "167":"Waypoint", "6":"Black Marsh", "1":"Rogue Encampment"}
        mixed = english | {"20":"被遗忘的高塔", "94":"毁灭的神庙", "167":"站"}
        for mode, labels in (("head", english), ("feet", mixed)):
            with self.subTest(mode=mode):
                s = profile(mode, labels=labels, columns=4, hidden=[6] if mode=="feet" else [])
                ids = [i for i, _, _ in render.SHOWCASE if i not in s["hidden"]]
                widths = adaptive.widths(styles.validate(s), s)
                full = compiler.compile_style(s)
                package = exporter.package(mode, full)
                exporter.verify(mode, package)
                code = exporter._pixel(mode, package)[1]
                image = render.render_rgb(code, mode, "showcase", *HD, background="flat")
                quick = compiler.compile_style(s, active=set(ids))
                self.assertEqual(image.tobytes(), render.render_rgb(
                    quick, mode, "showcase", *HD, background="flat").tobytes())
                plates = list(read_plates(image))
                self.assertEqual([len(row) for row in plates], [4,len(ids)-4])
                for i, (left, top, right, bottom) in zip(ids, sum(plates, []), strict=True):
                    self.assertAlmostEqual(right-left, 40+widths[i], delta=1)
                    self.assertEqual(bottom-top, 30)
                    marker = image.crop((left, top, left+28, bottom)).getbbox()
                    ink = image.crop((left+28, top, right, bottom)).getbbox()
                    self.assertIsNotNone(marker)
                    self.assertIsNotNone(ink)
                    self.assertLess(marker[2], 28)
                    self.assertGreaterEqual(ink[0], 3)
                    self.assertLessEqual(ink[2], right-left-28-3)
                    self.assertGreater(ink[2]-ink[0], widths[i]*.7)

    def test_proportional_and_text_only(self):
        s = profile("feet", autoWidth=True, showMarker=False, columns=2,
                    labels={"168":"iiii","20":"WWWW"}, hidden=[94,167,1,6])
        code = compiler.compile_style(s, active={168,20})
        image = render.render_rgb(code, "feet", "showcase", *HD, background="flat")
        [plates] = read_plates(image)
        short, long = plates
        self.assertGreater(long[2]-long[0], 2*(short[2]-short[0]))
        self.assertAlmostEqual(short[0]+long[2], HD[0], delta=1)
        self.assertAlmostEqual(long[0]-short[2], s["gapX"], delta=1)
        for box in plates:
            ink = image.crop(box).getbbox()
            self.assertAlmostEqual(ink[0]+ink[2], box[2]-box[0], delta=3)

    def test_fit_near_edges(self):
        ids = set(render.capture("head", "eight")[1024:1032])
        labels = {str(i): "W"*40 for i in ids}
        labels["167"] = "WP"
        for columns in range(1,5):
            for side, mode in enumerate(("head", "feet")):
                with self.subTest(mode=mode, columns=columns):
                    s = profile(mode, labels=labels, columns=columns, gapX=(4,32)[side],
                                scale=(140,85)[side], outline=True, shadow=True, arrowSize=115)
                    limits = styles.position_limits(s)
                    s.update(x=limits["x"][side], y=limits["y"][side])
                    code = compiler.compile_style(s, active=ids)
                    for size in ((640,480), HD):
                        w,h = size
                        image = render.render_rgb(code, mode, "eight", w, h, background="flat")
                        rows = list(read_plates(image))
                        self.assertEqual(len(rows), math.ceil(8/columns))
                        self.assertEqual(sum(map(len, rows)), 8)
                        for row in rows:
                            self.assertGreaterEqual(min(row[0][0], w-row[-1][2]), math.floor(w*24/1920))
                            self.assertAlmostEqual(row[0][0]+row[-1][2], 2*w*s["x"]/1000, delta=1)
                            for left,top,right,bottom in row:
                                self.assertGreaterEqual(min(top,h-bottom), math.floor(h*24/1080))
                                split = left+round(w*28*s["scale"]/192000)
                                self.assertIsNotNone(image.crop((left,top,split,bottom)).getbbox())
                                ink = image.crop((split,top,right,bottom)).getbbox()
                                self.assertIsNotNone(ink)
                                if size == HD:
                                    self.assertGreater(ink[0], 0)
                                    self.assertLess(ink[2], right-split)


if __name__ == "__main__":
    unittest.main()
