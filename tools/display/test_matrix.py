"""Exercise legal and illegal styles, then compile and inspect every exported ZIP."""
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import json
import unittest

import compiler
import exporter
import nav
import styles
import typeface


def caption_set(size):
    # Use shipped glyphs plus Latin letters. Replace the whole map so that
    # tests exercise the exact glyph ceiling regardless of repeated names.
    extra = "ABCDEFGHIJKLMNOPQRSTUVWXYZ" + "".join(chr(0x4e00+i) for i in range(200))
    chars = "".join(dict.fromkeys("".join(styles.NAMES) + extra))[:size]
    assert len(chars) == size
    keys = [str(i) for i, name in enumerate(styles.NAMES) if name]
    return {k: chars[4*i:4*i+4] or chars[0] for i, k in enumerate(keys)}


def at_corner(style, x, y):
    bounds = styles.position_limits(style)
    if style["mode"] == "edge":
        return dict(style, offsetX=bounds["offsetX"][x], offsetY=bounds["offsetY"][y])
    return dict(style, x=bounds["x"][x], y=bounds["y"][y])


def profiles(mode):
    base = styles.defaults(mode)
    yield "default", base
    minimum, maximum = [base | {k: pair[i] for k, pair in styles.limits(mode).items()} for i in (0, 1)]
    yield "minimum", at_corner(dict(minimum, textAlpha=1, markerAlpha=1), 0, 0)
    yield "maximum", at_corner(maximum, 1, 1)
    yield "markers-only", dict(base, showText=False, arrowShape="chevron", markerShape="cross")
    yield "labels-only", dict(base, showMarker=False, corners="round", outline=True)
    yield "zero-marker-alpha", dict(base, markerAlpha=0, backgroundAlpha=0, shadow=True)
    yield "zero-text-alpha", dict(base, textAlpha=0, markerShape="circle", arrowShape="triangle")
    yield "overrides", dict(base, colors={"167": "#000000", "92": "#FFFFFF"},
                            labels={"167": "WP", "92": "下水道一"}, background="#F4EED9")
    yield "visibility", dict(base, hideTown=not base["hideTown"], hideArrived=True, estimate="solid")
    # Simultaneous maximum atlas, all per-ID overrides, both text effects,
    # maximum stroke and scaling must still fit the FXC immediate buffer.
    labels = caption_set(typeface.LEGACY_GLYPHS)
    colors = {k: f"#{int(k)*123457 & 0xffffff:06X}" for k in labels}
    full = dict(maximum, labels=labels, colors=colors, hideArrived=True, hideTown=True,
                corners="square", arrowShape="chevron", markerShape="circle",
                outline=True, shadow=True, normal="#EBEBE0", boss="#D52348", quest="#70BF2B",
                waypoint="#18DDDB", arrived="#B3FF76", background="#142039")
    yield "full", at_corner(full, 0, 1)
    if mode == "edge":
        # Axis independence matters when dragging just one side of the frame.
        for x, y in ((0, 1), (1, 0)):
            style = dict(base, rangeX=styles.limits(mode)["rangeX"][x],
                         rangeY=styles.limits(mode)["rangeY"][y])
            yield f"range-{x}-{y}", at_corner(style, y, x)
    else:
        for cols in range(1, 5):
            s = dict(maximum, columns=cols, gapX=4, estimate="solid", markerShape="cross")
            yield f"columns-{cols}", at_corner(s, 1, 0)


class DisplayMatrix(unittest.TestCase):
    def test_layout_margins(self):
        # Measure cell edges, not the position-limit formula. Every possible
        # count must keep the safety gutter, including a short last row.
        count = 0
        for mode in ("head", "feet"):
            limits = styles.limits(mode)
            for cols, sx, sy, scale in product(range(1, 5), limits["gapX"], limits["gapY"], limits["scale"]):
                user = dict(styles.defaults(mode), columns=cols, gapX=sx, gapY=sy, scale=scale)
                for x, y in product((0, 1), repeat=2):
                    style = at_corner(user, x, y)
                    styles.validate(style)
                    for axis, side in (("x", x), ("y", y)):
                        with self.assertRaises(ValueError):
                            styles.validate(style | {axis: style[axis] + (1 if side else -1)})
                    for n in range(1, 9):
                        rows = (n + cols - 1) // cols
                        for i in range(n):
                            row, col = divmod(i, cols)
                            occupied = min(cols, n-row*cols)
                            dx = (col - (occupied-1)/2) * (116 + sx)
                            dy = (row - rows + 1.5) * (30 + sy) if rows > 1 else 0
                            cx = style["x"] * 1.92 + dx * scale / 100
                            cy = style["y"] * 1.08 + dy * scale / 100
                            clearance = min(min(cx, 1920-cx)-.58*scale, min(cy, 1080-cy)-.15*scale)
                            self.assertGreaterEqual(clearance + 1e-6, 24)
                            count += 1
        print(f"Checked {count} cell bounds at extreme panel placements", flush=True)

    def test_invalid_profiles(self):
        failures = 0
        for mode in styles.MODES:
            base = styles.defaults(mode)
            limits = styles.limits(mode)
            limits.update(styles.position_limits(base))
            invalid = [dict(schema="unknown"), dict(mode="../"), dict(arrowRadius=.5),
                       dict(showText=False, showMarker=False), dict(markerAlpha=0, showText=False),
                       dict(textAlpha=0, markerAlpha=0), dict(textAlpha=0, showMarker=False),
                       dict(font="../msyh.ttc"), dict(labels=caption_set(typeface.MAX_GLYPHS+1)),
                       dict(colors={"0": "#000000"}), dict(colors={"1": "not a color"}),
                       dict(labels={"167": "A"*(typeface.MAX_CHARS+1)}), dict(labels={"167": " "}),
                       dict(labels={"146": "X"}), dict(labels={"999": "X"})]
            for key, (low, high) in limits.items():
                invalid.extend({key: val} for val in (low-1, high+1, True, "1", 1.5, float("nan")))
            invalid.extend({key: 1} for key in styles.SWITCHES)
            invalid.extend({key: "unsupported"} for key in styles.CHOICES)
            invalid.extend({key: "#fff"} for key in styles.TINTS)
            for delta in invalid:
                with self.subTest(mode=mode, key=next(iter(delta))):
                    with self.assertRaises(ValueError):
                        compiler.compile_style(base | delta)
                    failures += 1
        with self.assertRaises(ValueError):
            styles.strict_json('{"x":1,"x":2}')
        print(f"Rejected {failures} invalid profiles and a duplicate field", flush=True)

    def check_export(self, case):
        name, style = case
        mode = style["mode"]
        code = compiler.compile_style(styles.strict_json(json.dumps(style)))
        baseline = exporter.info(mode)
        report = exporter.verify(mode, exporter.package(mode, code))
        self.assertEqual(report["psSha256"], nav.digest(code))
        self.assertEqual(report["csSha256"], baseline["csSha256"])
        self.assertEqual(report["fileCount"], 129)
        if name == "default":
            self.assertEqual(report, baseline)
            return
        self.assertEqual(report["changedFiles"], [nav.PS])
        self.assertNotEqual(report["psSha256"], baseline["psSha256"])
        print(mode, name, len(code), report["zipSha256"], flush=True)

    def test_exports(self):
        cases = [case for mode in styles.MODES for case in profiles(mode)]
        with ThreadPoolExecutor(max_workers=3) as pool:
            jobs = [(case, pool.submit(self.check_export, case)) for case in cases]
            for (name, style), job in jobs:
                with self.subTest(mode=style["mode"], case=name):
                    job.result()


if __name__ == "__main__":
    unittest.main()
