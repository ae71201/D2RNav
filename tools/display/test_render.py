"""Run the package and custom Edge shaders on D3D11 hardware or D2RNAV_DISPLAY_WARP=1."""
from io import BytesIO
from hashlib import sha256
from math import hypot
import struct
import unittest
from unittest.mock import patch

from PIL import Image, ImageChops

import compiler
import exporter
import render
import styles


def profiles():
    # records() uses the short-name preset's fixed 76 x 24 plates.
    base = dict(styles.defaults("edge"), locale=styles.COMPACT)
    # Keep the M reference projection for this suite. test_bounds covers
    # user-adjusted frames, including asymmetrical ranges and offsets.
    sizes = {k: v for k, v in styles.limits("edge").items()
             if k in ("fontSize", "stroke", "arrowSize", "markerSize")}
    yield "default", base
    yield "minimum", dict(base, **{k: v[0] for k, v in sizes.items()},
                          corners="round", arrowShape="chevron", markerShape="circle",
                          backgroundAlpha=0, textAlpha=65, markerAlpha=80)
    yield "maximum", dict(base, **{k: v[1] for k, v in sizes.items()},
                          corners="square", arrowShape="triangle", markerShape="cross",
                          backgroundAlpha=100, estimate="solid", outline=True, shadow=True)
    yield "hide", dict(base, hideTown=True, hideArrived=True)
    yield "only_marker", dict(base, showText=False, arrowSize=sizes["arrowSize"][1],
                              markerSize=sizes["markerSize"][1])
    yield "only_text", dict(base, showMarker=False)


def foreground(image, background="flat"):
    return ImageChops.difference(image, Image.new("RGB", image.size, render.BACKGROUND_RGB[background]))


def window(width, height):
    # M's centre viewport in output pixels, independent of the old Edge cache.
    s = min(2.5, max(.8, height/1080))
    return (s, width/2 + 2*s, height/2 - 8*s,
            min(.24*width - 16*s, 428*s), min(.255*height - 16*s, 253*s))


def records(scene, size, hide_arrived=False):
    """Reference directions from world positions, with M's marker and text clearances."""
    w = struct.unpack_from("<1024I", render.capture("edge", scene), 16)
    s, cx, cy, rx, ry = window(*size)
    unit = 28.8*size[1]/1080
    marks, captions = [], []
    for i in range(8):
        if not (w[225] >> 8) & ~(w[229] >> 8) & (1 << i):
            continue
        label = (w[252 + i//4] >> (8*(i%4))) & 255
        delta = []
        for shift in (0,16):
            fine = (w[229] >> (shift//4)) & 15
            fine = (fine if fine < 8 else fine-16)/16
            delta.append(sum(sign*((w[j]>>shift)&65535) for sign,j in
                             ((1,244+i),(1,240),(-1,228))) - fine)
        a,b = delta
        if hide_arrived and not w[225] & (1 << (16+i)) and a*a+b*b <= 16:
            continue
        dx = (a-b)*unit - 2*s
        dy = (a+b)*unit*.5 + 8*s
        ratio = max(1., abs(dx)/rx, abs(dy)/ry)
        x,y = dx/ratio, dy/ratio
        if ratio > 1:
            for _ in marks:
                if not any(hypot(x-mx, y-my) < 21*s for _,mx,my in marks):
                    break
                x -= 22*s*dx/hypot(dx,dy)
                y -= 22*s*dy/hypot(dx,dy)
        marks.append((label,x,y))

    def clamp(x, high):
        return max(-high, min(high, x))

    for label,x,y in marks:
        factor = max(.001, abs(x)/(54*s), abs(y)/(26*s))
        u = clamp(x-x/factor, rx-38*s)
        v = start = clamp(y-y/factor, ry-38*s)
        for j in range(1,11):
            if not ((abs(u)<51*s and abs(v)<19*s) or
                    any(abs(u-mx)<49*s and abs(v-my)<18*s for _,mx,my in marks) or
                    any(abs(u-lx)<82*s and abs(v-ly)<25*s for lx,ly in captions)):
                break
            v = clamp(start+(1 if j%2 else -1)*((j+1)//2)*26*s, ry-14*s)
        captions.append((u,v))
        yield label, round(x+cx), round(y+cy), round(u+cx), round(v+cy)


def peak(region):
    return max(channel[1] for channel in region.getextrema())


def clearance_px(mask):
    """Measure from the outermost changed sample centre to the 14-unit cutoff."""
    left, top, right, bottom = mask.getbbox()
    s, cx, cy, rx, ry = window(*mask.size)
    return 14*s + min(rx+left+.5-cx, ry+top+.5-cy, rx+cx-right+.5, ry+cy-bottom+.5)


class PreviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.addClassCleanup(render.close)
        cls.styles = dict(profiles())
        cls.code = {}
        for key, profile in cls.styles.items():
            shader = compiler.compile_style(profile)
            # The actual re-opened ZIP must have exactly this preview shader.
            data = exporter.package("edge", shader)
            report = exporter.verify("edge", data)
            if report["psSha256"] != sha256(shader).hexdigest():
                raise AssertionError("Preview shader differs from the exported shader")
            cls.code[key] = shader

    def draw(self, key, scene, size=(1920, 1080), direct=False):
        return render.render_rgb(self.code[key], "edge", scene, *size, direct=direct, background="flat")

    def test_no_old_cache_or_map_resources(self):
        # Keep a valid 2.1.0 layout proof, but erase its grid. The original
        # PS disappears. The new PS must ignore this unrelated data entirely.
        frame = bytearray(render.capture("edge", "dense"))
        struct.pack_into("<25I", frame, (4+256+168)*4, *([0]*25))
        expected = self.draw("default", "dense")
        official = exporter.original("edge")
        resources = exporter._interface(official)[2]
        for code in self.code.values():
            self.assertEqual(exporter._interface(code)[2], resources)
            self.assertNotEqual(official, code)
        with patch.object(render, "capture", return_value=bytes(frame)):
            old = render.render_rgb(official, "edge", "dense", 1920, 1080, background="flat")
            self.assertIsNone(foreground(old).getbbox())
            self.assertIsNone(ImageChops.difference(expected,self.draw("default", "dense")).getbbox())

    def test_layout_and_visibility(self):
        comparisons = checked = 0
        for key, profile in self.styles.items():
            for scene in ("dense", "mixed", "near", "arrived", "town"):
                with self.subTest(key=key, scene=scene):
                    image = self.draw(key, scene)
                    direct = self.draw(key, scene, direct=True)
                    diff = ImageChops.difference(image, direct)
                    self.assertIsNone(diff.getbbox(), "2.1.0 layout data changed the new presentation")
                    comparisons += 1
                    mask = foreground(image)
                    hidden = scene == "town" and profile["hideTown"]
                    self.assertEqual(mask.getbbox() is None, hidden)
                    if scene == "arrived" and profile["hideArrived"]:
                        self.assertIsNone(mask.crop((858, 460, 1062, 620)).getbbox())
                    for label, x, y, u, v in records(scene, image.size, profile["hideArrived"]):
                        marker = mask.crop((x-10, y-10, x+10, y+10))
                        text = mask.crop((u-32, v-9, u+32, v+9))
                        # Bright pixels prove the actual glyph/marker exists,
                        # rather than a blank caption plate. Disabled parts
                        # must leave the original background untouched.
                        for area, switch in ((marker, "showMarker"), (text, "showText")):
                            if profile[switch] and not hidden:
                                self.assertGreater(peak(area), 60, (label, switch))
                            else:
                                self.assertIsNone(area.getbbox(), (label, switch))
                        checked += 1
        print(f"Edge: {comparisons} identical pairs with/without old cache, {checked} records")

    def test_resolution_and_guard_pixels(self):
        count = checked = 0
        clearance = 4096
        for key in ("default", "minimum", "maximum"):
            for size in styles.RESOLUTIONS:
                width, height = size
                for scene in render.SCENES:
                    with self.subTest(key=key, size=size, scene=scene):
                        mask = foreground(self.draw(key, scene, size))
                        self.assertEqual(mask.size, size)
                        self.assertGreater(peak(mask), 60)
                        gap = clearance_px(mask)
                        self.assertGreaterEqual(gap, 1.)
                        clearance = min(clearance, gap)
                        s = window(width,height)[0]
                        for label,x,y,u,v in records(scene,size):
                            mw,tw,th = round(s*10),round(s*32),round(s*9)
                            self.assertGreater(peak(mask.crop((x-mw,y-mw,x+mw,y+mw))), 50, ("marker", label))
                            self.assertGreater(peak(mask.crop((u-tw,v-th,u+tw,v+th))), 50, ("label", label))
                            checked += 1
                        count += 1
        print(f"Edge: {count} frames, {len(styles.RESOLUTIONS)} resolutions, {checked} targets, "
              f"min guard left {clearance:.2f}px")

    def test_classic_tip_at_maximum_scale(self):
        # At minimum scale, allow both the full tip and its antialiasing
        # support. The classic tip is the longest available silhouette.
        scale = self.styles["only_marker"]["arrowSize"] / 100
        theoretical = .8*(14 - 11*scale) - .5/(.51*.891)
        self.assertGreaterEqual(theoretical, 1.)
        offsets = [(-60,60), (60,-60), (-60,-60), (60,60),
                   (-84,-7), (-7,-84), (84,7), (7,84)]
        frame = bytearray(render.capture("edge", "eight"))
        struct.pack_into("<I", frame, 4*(4+225), 0xff03)  # All eight exact.
        struct.pack_into("<8I", frame, 4*(4+244),
                         *(x+200 + ((y+200)<<16) for x,y in offsets))
        clearance = 4096
        with patch.object(render, "capture", return_value=bytes(frame)):
            for size in styles.RESOLUTIONS:
                with self.subTest(size=size):
                    mask = foreground(self.draw("only_marker", "eight", size))
                    gap = clearance_px(mask)
                    self.assertGreaterEqual(gap, 1.)
                    clearance = min(clearance, gap)
                    for label,x,y,_,_ in records("eight", size):
                        self.assertGreater(peak(mask.crop((x-8,y-8,x+8,y+8))), 100, label)
        print(f"Edge: {len(offsets)} directions, {len(styles.RESOLUTIONS)} resolutions, "
              f"tip guard {theoretical:.3f}px analytic, {clearance:.3f}px observed")

    def test_validation_and_png(self):
        code = self.code["default"]
        for args in ((code, "edge", "dense", 639, 480), (code, "edge", "dense", 1920, 2161),
                     (code, "edge", "invalid", 1920, 1080), (b"DXBC", "edge", "dense", 1920, 1080)):
            with self.assertRaises(ValueError):
                render.render_frame(*args)
        for mode in styles.MODES:
            for bg in ("scene", "light", "flat"):
                with self.subTest(mode=mode, background=bg):
                    ps = code if mode=="edge" else exporter.original(mode)
                    data = render.render_frame(ps, mode, "boss", 1280, 720, background=bg)
                    with Image.open(BytesIO(data)) as im:
                        self.assertEqual((im.format, im.size, im.mode), ("PNG", (1280, 720), "RGB"))
                        if bg in render.BACKGROUND_RGB:
                            self.assertEqual(im.getpixel((0,0)), render.BACKGROUND_RGB[bg])
                            self.assertIsNotNone(foreground(im, bg).getbbox())


if __name__ == "__main__":
    unittest.main()
