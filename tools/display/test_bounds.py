"""Independent checks for translating and resizing the Edge arrow rectangle."""
from itertools import product
from math import hypot, sqrt
import struct
import unittest
from unittest.mock import patch

from PIL import Image, ImageChops

import compiler
import edge_bounds
import render
import styles


def frame(points):
    """Give each direction its own slot. Skip all approximate and hidden flags."""
    data = bytearray(render.capture("edge", "eight"))
    struct.pack_into("<I", data, 4 * (4 + 225), 3 | (((1 << len(points)) - 1) << 8))
    struct.pack_into(f"<{len(points)}I", data, 4 * (4 + 244),
                     *(200 + a + ((200 + b) << 16) for a, b in points))
    return bytes(data)


def mask(shader, size, payload):
    with patch.object(render, "capture", return_value=payload):
        image = render.render_rgb(shader, "edge", "eight", *size, background="flat")
    return ImageChops.difference(image, Image.new("RGB", size, render.BACKGROUND_RGB["flat"]))


class EdgeBounds(unittest.TestCase):
    def test_m_reference(self):
        for w, h in styles.RESOLUTIONS:
            s = min(2.5, max(.8, h / 1080))
            expected = (w / 2 + 2*s, h / 2 - 8*s, min(.24*w - 16*s, 428*s),
                        min(.255*h - 16*s, 253*s))
            actual = edge_bounds.geometry(styles.defaults("edge"), w, h)
            for a, b in zip(actual, expected):
                self.assertAlmostEqual(a, b)

    def test_containment_and_bad_offsets(self):
        # Axis bounds are independent. Test all scale combinations at all
        # four corner offsets, including the lowest physical resolution.
        low, high = edge_bounds.RANGE
        count = 0
        for x, y in product(range(low, high+1), repeat=2):
            style = dict(rangeX=x, rangeY=y)
            limits = edge_bounds.offset_limits(style)
            for dx, dy in product(limits["offsetX"], limits["offsetY"]):
                style.update(offsetX=dx, offsetY=dy)
                for w, h in styles.RESOLUTIONS:
                    s = min(2.5, max(.8, h/1080))
                    cx, cy, rx, ry = edge_bounds.geometry(style, w, h)
                    self.assertAlmostEqual(cx, w * (.5 + dx/1000) + 2*s)
                    self.assertAlmostEqual(cy, h * (.5 + dy/1000) - 8*s)
                    edge = min(cx-rx, w-cx-rx, cy-ry, h-cy-ry)
                    self.assertGreaterEqual(edge + 1e-5, (14+24)*s)
                    # The whole four-subtile arrival circle must remain
                    # inside the rectangle under the normal projection.
                    radius = sqrt(2)*4*28.8*h/1080
                    self.assertGreaterEqual(rx - abs(cx - w/2), radius)
                    self.assertGreaterEqual(ry - abs(cy - h/2), radius/2)
                    count += 1
        rejected = 0
        for scale in range(low, high+1):
            style = dict(styles.defaults("edge"), rangeX=scale, rangeY=scale)
            for k, (lo, hi) in edge_bounds.offset_limits(style).items():
                for value in (lo-1, hi+1):
                    with self.assertRaises(ValueError):
                        styles.validate(style | {k: value})
                    rejected += 1
        print(f"Edge geometry: {count} frame bounds, {rejected} adjacent invalid offsets rejected")

    def test_rays_and_pins(self):
        self.addCleanup(render.close)
        # Four axes and four diagonals. Test bearings, not just any nonzero
        # pixels near the expected stretched frame.
        directions = [(100, -100), (-100, 100), (100, 100), (-100, -100),
                      (120, 40), (-120, -40), (40, 120), (-40, -120)]
        arrows = frame(directions)
        pin = frame([(3, -2)])
        ids = set(arrows[1024:1032])
        samples, minimum = 0, 4096
        for x, y in product(edge_bounds.RANGE, repeat=2):
            style = dict(styles.defaults("edge"), rangeX=x, rangeY=y,
                         showText=False, arrowSize=103, markerSize=110)
            limits = edge_bounds.offset_limits(style)
            for dx, dy in product(limits["offsetX"], limits["offsetY"]):
                style.update(offsetX=dx, offsetY=dy)
                shader = compiler.compile_style(style, active=ids)
                for w,h in styles.RESOLUTIONS:
                    with self.subTest(size=(w,h), scale=(x,y), translation=(dx,dy)):
                        s, unit = min(2.5, max(.8, h/1080)), 28.8*h/1080
                        cx,cy,rx,ry = edge_bounds.geometry(style, w, h)
                        image = mask(shader, (w,h), arrows)
                        left,top,right,bottom = image.getbbox()
                        gap = 14*s + min(left+.5-(cx-rx), (cx+rx)-right+.5,
                                         top+.5-(cy-ry), (cy+ry)-bottom+.5)
                        self.assertGreaterEqual(gap, 1.)
                        minimum = min(minimum, gap)
                        ox,oy = w/2 + 2*s, h/2 - 8*s
                        for a,b in directions:
                            u,v = (a-b)*unit - 2*s, (a+b)*unit/2 + 8*s
                            # Solve the four line intersections in framebuffer
                            # coordinates and pick the first forward hit.
                            hits = [(k-ox)/u for k in (cx-rx, cx+rx)]
                            hits += [(k-oy)/v for k in (cy-ry, cy+ry)]
                            t = min(k for k in hits if k>0)
                            # A real arrow has a solid tip along the original
                            # direction and no ink directly behind its notch.
                            for sign, visible in ((1, True), (-1, False)):
                                q = t+sign*6*s/hypot(u,v)
                                color = image.getpixel((int(ox+q*u), int(oy+q*v)))
                                self.assertEqual(max(color) > 40, visible, (a,b,color))
                        if h in (480,1080):
                            l,t,r,b = mask(shader,(w,h),pin).getbbox()
                            self.assertAlmostEqual((l+r)/2, w/2 + 5*unit, delta=.6)
                            self.assertAlmostEqual((t+b)/2, h/2 + unit/2, delta=.6)
                        samples += 1
        print(f"Edge: {samples} translated frames × 8 bearings; minimum tip allowance {minimum:.2f}px")

    def test_compact_labels(self):
        # Before using an adjacent column, D2RNavM's last vertical
        # candidate could land over another caption at these offsets.
        self.addCleanup(render.close)
        ids = {i for i, _, _ in render.SHOWCASE}
        for x, y in ((-32, -61), (-3, -61), (-2, 92)):
            with self.subTest(x=x, y=y):
                style = dict(styles.defaults("edge"), locale=styles.COMPACT, rangeX=70, rangeY=70,
                             offsetX=x, offsetY=y, showMarker=False, arrived="#FFFFFF",
                             background="#FFFFFF", colors={str(i): "#FFFFFF" for i in ids})
                code = compiler.compile_style(style, active=ids)
                image = render.render_rgb(code, "edge", "showcase", 640, 480, background="flat")
                # Paint captions solid white, then count disjoint full-sized
                # plates without assuming how their order is resolved.
                pixels = {(i%640, i//640) for i, v in enumerate(image.getchannel("R").tobytes()) if v > 192}
                plates = []
                while pixels:
                    component = [pixels.pop()]
                    for a, b in component:
                        for p in ((a+1,b), (a-1,b), (a,b+1), (a,b-1)):
                            if p in pixels:
                                pixels.remove(p)
                                component.append(p)
                    plates.append(len(component))
                self.assertEqual(len(plates), len(render.SHOWCASE), plates)
                self.assertTrue(all(1040 < area < 1240 for area in plates), plates)


if __name__ == "__main__":
    unittest.main()
