"""Inspect the Head and Feet pixel shaders read back from in-memory exports."""
from io import BytesIO
from itertools import product
import math
import unittest
from zipfile import ZipFile, Path as ZipPath

from PIL import Image, ImageChops

import compiler
import exporter
import nav
import render
import styles
import typeface
from scripts.wayfinder.compat.pso.check import Package


MODES = ("head", "feet")
HD = (1920, 1080)
FLAT = render.BACKGROUND_RGB["flat"]


def fixed_panel(mode):
    """box() checks the compact preset's fixed 116 x 30 cells."""
    return dict(styles.defaults(mode), locale=styles.COMPACT)


def difference(image):
    return ImageChops.difference(image, Image.new("RGB", image.size, FLAT))


def box(profile, size, count, index):
    """Independent reference cell bounds in physical screen coordinates."""
    w, h = size
    sx, sy = profile["scale"] * w / 192000, profile["scale"] * h / 108000
    cols = profile["columns"]
    rows = math.ceil(count / cols)
    row, col = divmod(index, cols)
    row_count = min(cols, count - row*cols)
    x = w * profile["x"]/1000 + sx * (116+profile["gapX"]) * (col-(row_count-1)/2)
    y = h * profile["y"]/1000
    if rows > 1:
        y -= sy * (30+profile["gapY"]) * (rows-row-1.5)
    return (x-58*sx, y-15*sy, x+58*sx, y+15*sy)


def cell(image, profile, index, count=7):
    return image.crop(tuple(round(n) for n in box(profile, HD, count, index)))


def peaks(image):
    return tuple(v for _, v in image.getextrema())


class PanelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.addClassCleanup(render.close)

    def export(self, style):
        mode = style["mode"]
        preview = compiler.compile_style(style)
        payload = exporter.package(mode, preview)
        info = exporter.verify(mode, payload)
        self.assertEqual(info["csSha256"], exporter.info(mode)["csSha256"])
        with ZipFile(BytesIO(payload)) as archive:
            code = Package(ZipPath(archive, nav.prefix(mode) + nav.PS))[0].code
        self.assertTrue(preview == code)
        return code

    def draw(self, style, scene="dense", size=HD, code=None):
        return render.render_rgb(code or self.export(style), style["mode"], scene, *size, background="flat")

    def check_cells(self, image, style, count):
        """Every plate must span its full intended dimensions, with both ink regions present."""
        width, height = image.size
        mask = difference(image)
        self.assertIsNotNone(mask.getbbox())
        left, top, right, bottom = mask.getbbox()
        gap = min(left, top, width-right, height-bottom)
        self.assertGreaterEqual(gap, math.floor(24 * min(width/1920, height/1080)))
        for i in range(count):
            l, t, r, b = box(style, image.size, count, i)
            rect = (math.floor(l), math.floor(t), math.ceil(r), math.ceil(b))
            part = mask.crop(rect)
            self.assertIsNotNone(part.getbbox(), i)
            x0, y0, x1, y1 = part.getbbox()
            self.assertLessEqual(max(abs(x0+rect[0]-l), abs(y0+rect[1]-t),
                                     abs(x1+rect[0]-r), abs(y1+rect[1]-b)), 1.01, i)
            split = round(l+(r-l)*28/116)-rect[0]
            for a, z in ((0, split), (split, part.width)):
                self.assertGreater(max(peaks(part.crop((a, 0, z, part.height)))), 60, i)
            mask.paste(0, rect)
        self.assertIsNone(mask.getbbox(), "Unexpected ink outside visible cells")
        return gap

    def test_extreme_positions(self):
        frames = 0
        min_gap = 9999
        for mode, cols, x, y in product(MODES, range(1, 5), range(2), range(2)):
            style = dict(fixed_panel(mode), columns=cols, gapX=(4, 32)[x],
                         gapY=(4, 32)[y], scale=140 if x == y else 85,
                         corners="square", markerSize=110, arrowSize=115)
            bounds = styles.position_limits(style)
            style.update(x=bounds["x"][x], y=bounds["y"][y])
            with self.subTest(mode=mode, columns=cols, x=x, y=y):
                code = self.export(style)
                for size in ((640, 480), HD, (3840, 2160) if x == y else (1280, 720)):
                    image = self.draw(style, "eight", size, code)
                    min_gap = min(min_gap, self.check_cells(image, style, 8))
                    frames += 1
        print(f"Panel corners: {frames} frames, {8*frames} cells, minimum gap {min_gap}px", flush=True)

    def test_town_and_arrival(self):
        for mode in MODES:
            with self.subTest(mode=mode):
                standard = fixed_panel(mode)
                code = self.export(standard)
                self.assertIsNone(difference(self.draw(standard, "town", code=code)).getbbox())
                self.check_cells(self.draw(standard, "arrived", code=code), standard, 7)
                user = dict(standard, hideTown=False, hideArrived=True)
                code = self.export(user)
                for scene, count in (("arrived", 6), ("near", 7), ("town", 2)):
                    self.check_cells(self.draw(user, scene, code=code), user, count)

    def test_independent_visibility_and_opacity(self):
        for mode in MODES:
            with self.subTest(mode=mode):
                # The first real Bazaar destination is the quest temple.
                base = dict(fixed_panel(mode), quest="#FFFFFF", backgroundAlpha=0)
                def first(**options):
                    return cell(self.draw(base | options), base, 0)
                marker = difference(first(showText=False))
                text = difference(first(showMarker=False))
                self.assertIsNotNone(marker.getbbox())
                self.assertIsNotNone(text.getbbox())
                self.assertGreaterEqual(marker.getbbox()[0], 46)
                self.assertLessEqual(marker.getbbox()[2], 70)
                self.assertGreater(text.getbbox()[2]-text.getbbox()[0], 50)
                self.assertGreaterEqual(text.getbbox()[0], 17)
                self.assertEqual(first(textAlpha=0).tobytes(), first(showText=False).tobytes())
                self.assertEqual(first(markerAlpha=0).tobytes(), first(showMarker=False).tobytes())
                half = first(textAlpha=50, markerAlpha=50)
                for x0, x1 in ((0, 28), (28, 116)):
                    peak = peaks(half.crop((x0, 0, x1, 30)))
                    for channel, bg in zip(peak, FLAT):
                        self.assertAlmostEqual(channel, (255 + bg)/2, delta=2)
                self.assertEqual(half.getpixel((28, 15)), FLAT)
                paper = first(backgroundAlpha=50, background="#FFFFFF")
                for channel, bg in zip(paper.getpixel((28, 15)), FLAT):
                    self.assertAlmostEqual(channel, (255 + bg)/2, delta=2)

    def test_actual_quest_entrances(self):
        # Verify the two quest entrances using real 2.1.0 captures and the
        # existing Boss fixture, independent of the synthetic showcase.
        for mode in MODES:
            with self.subTest(mode=mode):
                style = dict(fixed_panel(mode), quest="#00FF00", boss="#FF0000",
                             normal="#0000FF", backgroundAlpha=100, corners="square")
                code = self.export(style)
                bazaar = self.draw(style, "dense", code=code)
                self.assertEqual(peaks(cell(bazaar, style, 0)), (0, 255, 0))  # 94
                self.assertEqual(peaks(cell(bazaar, style, 1)), (0, 0, 255))  # 95
                boss = self.draw(style, "boss", code=code)
                self.assertEqual(peaks(cell(boss, style, 1, 5)), (0, 255, 0))  # 20
                self.assertEqual(peaks(cell(boss, style, 2, 5)), (255, 0, 0))  # 142

    def test_per_id_color_and_typography(self):
        for mode in MODES:
            with self.subTest(mode=mode):
                # Square opaque plates make every non-ink pixel black. With
                # cut corners the reference background would affect RGB peaks.
                base = dict(fixed_panel(mode), colors={"92": "#0000FF", "167": "#00FF00", "142": "#FF0000"},
                            corners="square", backgroundAlpha=100, labels={"167": "W"})
                code = self.export(base)
                shot = self.draw(base, code=code)
                for i in (3, 4):
                    self.assertEqual(peaks(cell(shot, base, i)), (0, 0, 255))
                self.assertEqual(peaks(cell(shot, base, 6)), (0, 255, 0))
                self.assertEqual(peaks(cell(self.draw(base, "boss", code=code), base, 2, 5)), (255, 0, 0))
                def caption(img):
                    return cell(img, base, 6).crop((28, 0, 116, 30))
                narrow = caption(shot)
                wide = caption(self.draw(dict(base, labels={"167": "WWWW"})))
                self.assertGreater(wide.getbbox()[2] - wide.getbbox()[0], 3*narrow.width/5)
                self.assertLess(narrow.getbbox()[2] - narrow.getbbox()[0], 24)
                bright = dict(base, background="#9CA5AF")
                plain = caption(self.draw(bright))
                variants = [dict(shadow=True), dict(outline=True), dict(fontSize=16)]
                if "yahei-bold" in typeface.fonts():
                    variants.append(dict(font="yahei-bold"))
                for delta in variants:
                    changed = caption(self.draw(bright | delta))
                    self.assertIsNotNone(ImageChops.difference(changed, plain).getbbox(), delta)


if __name__ == "__main__":
    unittest.main()
