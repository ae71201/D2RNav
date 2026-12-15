"""The editor's six synthetic targets must all render on the same grid."""
import struct
import unittest
from unittest.mock import patch

from PIL import ImageChops

import compiler
import render
import styles
from test_panel import box, peaks
from test_render import records, window


TARGETS = {
    168: ("迪亚波罗", "boss"),
    20: ("遗忘之塔", "quest"),
    94: ("毁灭神庙", "quest"),
    167: ("小站", "waypoint"),
    6: ("黑色沼泽", "normal"),
    1: ("流亡营地", "arrived"),
}


def regions(image, style):
    """Separate caption and marker samples using the independent layout references."""
    if style["mode"] == "edge":
        s = window(*image.size)[0]
        for label, x, y, u, v in records("showcase", image.size):
            yield label, image.crop((x-9*s, y-9*s, x+9*s, y+9*s)), image.crop(
                (u-30*s, v-8*s, u+30*s, v+8*s))
    else:
        for i, label in enumerate(TARGETS):
            l, t, r, b = box(style, image.size, len(TARGETS), i)
            cut = l+(r-l)*28/116
            yield label, image.crop((l, t, cut, b)), image.crop((cut, t, r, b))


class ShowcaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.addClassCleanup(render.close)

    def test_slots(self):
        frame = render.capture("edge", "showcase")
        w = struct.unpack_from("<1024I", frame, 16)
        self.assertEqual(frame[1024:1032], bytes(TARGETS)+bytes(2))
        self.assertEqual((w[225] >> 8) & 255, 0x3f)
        self.assertEqual((w[225] >> 16) & 255, 1 << 4)
        for i, (label, (name, category)) in enumerate(TARGETS.items()):
            self.assertEqual(styles.NAMES[label], name)
            delta = [((w[244+i] >> shift) & 65535) - ((w[228] >> shift) & 65535)
                     for shift in (0, 16)]
            arrived = sum(d*d for d in delta) <= 16
            self.assertEqual("arrived" if arrived else styles.category(label), category)

    def test_grid_and_tints(self):
        for mode in styles.MODES:
            # regions() measures fixed-width plates for the short-name preset.
            style = dict(styles.defaults(mode), locale=styles.COMPACT)
            code = compiler.compile_style(style, active=set(TARGETS))
            for w, h in styles.RESOLUTIONS:
                with self.subTest(mode=mode, size=(w, h)):
                    image = render.render_rgb(code, mode, "showcase", w, h)
                    with patch.object(render, "capture", return_value=bytes(4112)):
                        blank = render.render_rgb(code, mode, "showcase", w, h)
                    # All of the player's cross remains visible including at 640x480.
                    a = round(min(10*window(w, h)[0], h/60-5)+2)
                    center = (w//2-a, h//2-a, w//2+a, h//2+a)
                    self.assertGreater(max(peaks(blank.crop(center))), 80)
                    self.assertIsNone(ImageChops.difference(
                        image.crop(center), blank.crop(center)).getbbox())
                    samples = list(regions(image, style))
                    self.assertEqual([label for label, *_ in samples], list(TARGETS))
                    for label, marker, caption in samples:
                        name, category = TARGETS[label]
                        tint = bytes.fromhex(style[category][1:])
                        # Preserve channel order even with antialiasing on small glyphs.
                        for tile in (marker, caption):
                            actual = peaks(tile)
                            self.assertGreater(max(actual), 65, name)
                            self.assertEqual(sorted(range(3), key=actual.__getitem__),
                                             sorted(range(3), key=tint.__getitem__), name)

    def test_hide_arrived(self):
        """Hiding arrival should lay out the other five as a fresh five-slot frame."""
        for mode in styles.MODES:
            with self.subTest(mode=mode):
                style = styles.defaults(mode)
                default = compiler.compile_style(style, active=set(TARGETS))
                hidden = compiler.compile_style(dict(style, hideArrived=True), active=set(TARGETS))
                frame = bytearray(render.capture(mode, "showcase"))
                frame[16 + 225*4 + 1] &= ~(1 << 5)
                for size in ((640, 480), (1920, 1080)):
                    image = render.render_rgb(hidden, mode, "showcase", *size)
                    with patch.object(render, "capture", return_value=bytes(frame)):
                        expected = render.render_rgb(default, mode, "showcase", *size)
                    self.assertIsNone(ImageChops.difference(image, expected).getbbox())


if __name__ == "__main__":
    unittest.main()
