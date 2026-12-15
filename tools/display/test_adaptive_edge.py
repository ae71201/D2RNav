"""Measure proportional Edge plates on the actual D3D11 output."""
from math import ceil
import unittest
from unittest.mock import patch

from PIL import ImageChops

import adaptive
import compiler
import edge_bounds
import render
import styles
from test_render import foreground
from test_bounds import frame


MIXED = {"168": "Diablo", "20": "Forgotten Tower", "94": "毁灭的神庙",
         "167": "Waypoint", "6": "Black Marsh", "1": "Rogue Encampment",
         "95": "Disused Fane", "81": "Upper Kurast", "92": "Sewers Level 1",
         "79": "Lower Kurast", "142": "The Countess"}


def plates(image):
    """Bound each solid white plate by independently tracking its occupied pixels."""
    mask = image.getchannel("R").point(lambda v: 255 if v > 192 else 0)
    if mask.getbbox():
        left, top, _, _ = mask.getbbox()
        region = mask.crop(mask.getbbox())
        points = {(i % region.width + left, i // region.width + top)
                  for i, v in enumerate(region.tobytes()) if v}
        while points:
            queue = [points.pop()]
            for x, y in queue:
                for p in ((x+1,y),(x-1,y),(x,y+1),(x,y-1)):
                    if p in points:
                        points.remove(p)
                        queue.append(p)
            xs, ys = zip(*queue)
            yield min(xs), min(ys), max(xs)+1, max(ys)+1


class AdaptiveEdge(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.addClassCleanup(render.close)

    def test_widths(self):
        # Same character count, different ink widths. Include 40-character
        # input at the maximum design width and a narrow three-letter word.
        names = {"168":"iiiiii", "20":"WWWWWW", "94":"毁灭的神庙",
                 "167":"Any", "6":"W"*40, "1":"Rogue Encampment"}
        style = dict(styles.defaults("edge"), labels=names, showMarker=False,
                     background="#FFFFFF", arrived="#FFFFFF", colors=dict.fromkeys(names,"#FFFFFF"))
        widths = adaptive.widths(styles.validate(style), style)
        self.assertGreater(widths[20], widths[168])
        code = compiler.compile_style(style, active=set(map(int,names)))
        frame = bytearray(render.capture("edge", "showcase"))
        frame[16+225*4+1] = 1
        frame[16+225*4+2] = 0
        for label in map(int,names):
            frame[1024] = label
            with self.subTest(target=label), patch.object(render, "capture", return_value=bytes(frame)):
                image = render.render_rgb(code, "edge", "showcase", 1920, 1080, background="flat")
                (l,t,r,b), = plates(image)
                self.assertAlmostEqual(r-l, max(24, 2*ceil(widths[label]*.5)+12), delta=1)
                self.assertAlmostEqual(b-t, 24, delta=1)

    def test_clearance(self):
        checks = 0
        for percent, dx, dy in ((100,0,0),(70,0,0),(70,-32,-61),(70,-2,92)):
            style = dict(styles.defaults("edge"), labels=MIXED, rangeX=percent, rangeY=percent,
                         offsetX=dx, offsetY=dy, arrowSize=103, markerSize=110,
                         background="#FFFFFF", arrived="#FFFFFF", colors=dict.fromkeys(MIXED,"#FFFFFF"))
            ids = set(map(int,MIXED))
            captions = compiler.compile_style(dict(style, showMarker=False), active=ids)
            arrows = compiler.compile_style(dict(style, showText=False), active=ids)
            for scene,count in (("showcase",6), ("eight",8), ("dense",7)):
                for w,h in ((640,480), (1280,720), (1920,1080), (3440,1440)):
                    with self.subTest(scene=scene, size=(w,h), view=(percent,dx,dy)):
                        cx, cy, rx, ry = edge_bounds.geometry(style,w,h)
                        marks = foreground(render.render_rgb(arrows,"edge",scene,w,h,background="flat"))
                        labels = render.render_rgb(captions,"edge",scene,w,h,background="flat")
                        self.assertIsNone(ImageChops.darker(marks,foreground(labels)).getbbox())
                        boxes = list(plates(labels))
                        self.assertEqual(len(boxes),count,boxes)
                        for l,t,r,b in boxes:
                            self.assertGreaterEqual(min(l-cx+rx,t-cy+ry,cx+rx-r,cy+ry-b),0)
                            self.assertAlmostEqual(b-t,24*max(.8,h/1080),delta=1.5)
                        checks+=len(boxes)
        print(f"Adaptive Edge: {checks} independent label bounds, no marker overlap")

    def test_crowded_pins(self):
        # Eight long names and near pins can consume every centre row.
        # Use the ends of the frame without covering any of those pins.
        names = dict.fromkeys(MIXED,"The Worldstone Keep Level 2")
        style = dict(styles.defaults("edge"), labels=names, rangeX=70, rangeY=70,
                     markerSize=110, background="#FFFFFF", arrived="#FFFFFF",
                     colors=dict.fromkeys(MIXED,"#FFFFFF"))
        ids=set(map(int,MIXED))
        labels=compiler.compile_style(dict(style,showMarker=False),active=ids)
        markers=compiler.compile_style(dict(style,showText=False),active=ids)
        samples = [
            [(-4,0),(1,-6),(6,1),(6,4),(-4,-7),(-1,-8),(3,-1),(5,3)],
            [(3,7),(-1,-4),(-9,-3),(-5,-2),(-4,-2),(0,-3),(-4,-8),(4,-1)],
            [(-5,1),(2,7),(6,0),(-4,-1),(3,0),(6,2),(5,3),(2,6)],
        ]
        for points in samples:
            with self.subTest(points=points), patch.object(render,"capture",return_value=frame(points)):
                image=render.render_rgb(labels,"edge","eight",640,480,background="flat")
                pins=render.render_rgb(markers,"edge","eight",640,480,background="flat")
                self.assertEqual(len(list(plates(image))),8)
                self.assertIsNone(ImageChops.darker(foreground(image),foreground(pins)).getbbox())


if __name__ == "__main__":
    unittest.main()
