"""ID filters must remove whole targets before projection and panel layout."""
from io import BytesIO
import unittest
from unittest.mock import patch
from zipfile import Path as ZipPath, ZipFile

from PIL import ImageChops

import compiler
import exporter
import nav
import render
import styles
from scripts.wayfinder.compat.pso.check import Package
from test_matrix import profiles
from test_render import foreground


IDS = [i for i, name in enumerate(styles.NAMES) if name]
FLAGS = 16 + 225*4


def visible_copy(frame, hidden):
    """Reference input with the selected slots missing, retaining sparse order."""
    copy = bytearray(frame)
    for i, label in enumerate(frame[1024:1032]):
        if label in hidden:
            copy[FLAGS+1] &= ~(1 << i)
            copy[FLAGS+2] &= ~(1 << i)
    return bytes(copy)


class HiddenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.addClassCleanup(render.close)

    def test_import(self):
        for mode in styles.MODES:
            base = styles.defaults(mode)
            self.assertEqual(base["hidden"], [])
            legacy = {k:v for k, v in base.items() if k != "hidden"}
            self.assertEqual(styles.imported(legacy), base)
            if mode == "edge":
                legacy = {k:v for k, v in legacy.items() if k not in styles.EDGE_DEFAULTS}
                self.assertEqual(styles.imported(legacy), base)
            self.assertEqual(styles.imported(dict(legacy, hidden=[94])), dict(base, hidden=[94]))
            for bad in (None, 1, "1", {}, [True], [1.0], ["1"], [[1]], [0], [-1],
                        [137], [146], [173], [256], [94, 1, 94]):
                with self.subTest(mode=mode, bad=bad), self.assertRaises(ValueError):
                    styles.validate(styles.imported(dict(legacy, hidden=bad)))

    def export(self, style):
        mode = style["mode"]
        code = compiler.compile_style(style)
        payload = exporter.package(mode, code)
        report = exporter.verify(mode, payload)
        self.assertEqual(report["csSha256"], exporter.info(mode)["csSha256"])
        self.assertEqual(report["changedFiles"], [nav.PS])
        with ZipFile(BytesIO(payload)) as archive:
            actual = Package(ZipPath(archive, nav.prefix(mode) + nav.PS))[0].code
        self.assertTrue(code == actual)
        return actual

    def test_filtered_layout(self):
        # Include early, late, approximate, duplicate, and arrived slots.
        for mode in styles.MODES:
            hidden = [6, 20, 92, 142, 167]
            style = dict(styles.defaults(mode), labels={"94":"神庙"}, hideArrived=True)
            filtered = dict(style, hidden=hidden)
            exported = self.export(filtered)
            for scene in ("showcase", "eight", "dense"):
                frame = render.capture(mode, scene)
                active = set(frame[1024:1032]) - {0}
                quick = compiler.compile_style(filtered, active=active)
                reference = compiler.compile_style(style, active=active)
                for size in ((640, 480), (1920, 1080)):
                    with self.subTest(mode=mode, scene=scene, size=size):
                        with patch.object(render, "capture", return_value=visible_copy(frame, hidden)):
                            expected = render.render_rgb(reference, mode, scene, *size, background="flat")
                        self.assertIsNotNone(foreground(expected).getbbox())
                        for code in (quick, exported):
                            image = render.render_rgb(code, mode, scene, *size, background="flat")
                            self.assertIsNone(ImageChops.difference(expected, image).getbbox())

    def test_mask_word_boundaries(self):
        # Adjacent IDs on opposite sides of a 32-bit word must be independent.
        labels = (31, 32, 63, 64, 95, 96, 127, 128)
        hidden = [31, 64, 95, 128]
        for mode in styles.MODES:
            frame = bytearray(render.capture(mode, "eight"))
            frame[1024:1032] = bytes(labels)
            for text in (False, True):
                style = dict(styles.defaults(mode), showText=text, showMarker=not text)
                reference = compiler.compile_style(style, active=labels)
                code = compiler.compile_style(dict(style, hidden=hidden), active=labels)
                with self.subTest(mode=mode, text=text):
                    with patch.object(render, "capture", return_value=visible_copy(frame, hidden)):
                        expected = render.render_rgb(reference, mode, "eight", 1280, 720, background="flat")
                    self.assertIsNotNone(foreground(expected).getbbox())
                    with patch.object(render, "capture", return_value=bytes(frame)):
                        image = render.render_rgb(code, mode, "eight", 1280, 720, background="flat")
                    self.assertIsNone(ImageChops.difference(expected, image).getbbox())

    def test_all_hidden_at_atlas_limit(self):
        # Full compact atlas, every colour overridden, with outline and shadow. The
        # bitset must fit alongside the largest existing immediate buffer.
        for mode in styles.MODES:
            full = dict(profiles(mode))["full"]
            style = dict(full, hidden=IDS)
            exported = self.export(style)
            with self.subTest(mode=mode):
                quick = compiler.compile_style(style, active={i for i, _, _ in render.SHOWCASE})
                image = render.render_rgb(quick, mode, "showcase", 640, 480, background="flat")
                self.assertIsNone(foreground(image).getbbox())
            for start in range(0, len(IDS), 8):
                chunk = IDS[start:start+8]
                frame = bytearray(render.capture(mode, "eight"))
                frame[1024:1032] = bytes(chunk).ljust(8, b"\0")
                frame[FLAGS+1] = (1 << len(chunk)) - 1
                frame[FLAGS+2] = 0
                with self.subTest(mode=mode, ids=chunk), patch.object(render, "capture", return_value=bytes(frame)):
                    image = render.render_rgb(exported, mode, "eight", 640, 480, background="flat")
                    self.assertIsNone(foreground(image).getbbox())


if __name__ == "__main__":
    unittest.main()
