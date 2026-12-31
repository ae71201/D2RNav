"""Map-only walking specialization and the 4.4.0 output contract."""
from pathlib import Path
import re
import sys
from unittest import TestCase, mock, skipUnless
from zipfile import ZipFile

from tools.bin_full.compute import portable
from tools.display import grid_preview, navwatch as nw, pixel_editor
from tools.pixel import profiles


class WalkingMode(TestCase):
    @skipUnless(sys.platform == "win32", "Windows D3D11 required")
    def test_walk_record_mask_with_missing_paths(self):
        """Run the actual record writer for every combination of valid and routed slots."""
        from tools.display import render

        self.addCleanup(render.close)
        layout = profiles.read(profiles.HERE / "compute/nav/walk_layout.hlsli")
        # The two map sizes share the prefix mask. Use short routes; alternate
        # between the direct and projected (maze) length banks.
        shader = """
struct Guide { uint valid,approx; int2 hero; float2 fine; };
static uint packet[124], cells[860];
static uint4 lookup[48];
static uint routes;
uint walkLength(uint i){return (routes>>i)&1u;}
uint walkStride(uint m){return 56u/max(1u,countbits(m));}
int2 unpack(uint word){return int2(word&65535u, word>>16);}
bool isArrived(float2 v,bool approx){return false;}
""" + layout[layout.index("float walkFraction"):layout.index("void walkCover")] + layout[layout.index("uint walkAliases"):] + """
float4 main(float4 p:SV_Position):SV_Target{
    Guide g=(Guide)0;
    g.valid=uint(p.y)&255u;
    routes=uint(p.x)&255u;
    cells[859]=uint(p.x>=256.);
    packet[36]=0x04030201u; packet[37]=0x08070605u;
    [unroll]for(uint i=0;i<8;i++)cells[768+i]=walkLength(i);
    uint n=walkMarkers(g,float2(428.,253.),1u);
    uint m=walkMarkers(g,float2(285.,143.),2u);
    uint last=n?lookup[24u+max(1u,n)-1u].w&255u:0u;
    return float4(float3(packet[123],m,last)/255.,1.);
}
"""
        image = render.render_rgb(nw.d3dcompile.compile_resolve(shader), "edge", "boss",
                                  640, 480, background="flat")
        for valid in range(256):
            for routes in range(256):
                kept = valid & routes
                n = kept.bit_count()
                expected = ((1 << n) - 1, n, kept.bit_length())
                for x in (routes, routes + 256):
                    self.assertEqual(image.getpixel((x, valid)), expected, (valid, x))

    def test_line_style_only_affects_active_walking(self):
        style = dict(walkLineStyle="dashed", walkLineWidth=175, walkLineAlpha=35)
        old = nw.settings(dict(mode="Map", walking=True))
        self.assertEqual(old["walkLineWidth"], 100)
        self.assertEqual((old["walkLineStyle"], old["walkLineAlpha"]), ("solid", 100))
        for mode in nw.MODES:
            profile = nw.editor_defaults(mode=mode)
            self.assertEqual(nw.effective(profile), nw.effective(profile | style))
        self.assertEqual(nw.effective(old | dict(navigation=False)),
                         nw.effective(old | style | dict(navigation=False)))
        for labels in (False, True):
            original = old | dict(labels=labels, labelAlpha=63, plateAlpha=47, navAlpha=80)
            self.assertEqual(nw.effective(original) | style, nw.effective(original | style))

    def test_dashes_continue_through_corners_and_duplicate_points(self):
        path = [(0, 0), (5, 0), (5, 0), (5, 10), (15, 10)]
        self.assertEqual(list(grid_preview._walking_dashes(path, 1)), [
            [(0, 0), (5, 0)], [(5, 0), (5, 7)], [(9, 10), (15, 10)]])

    def test_line_preview_keeps_captions_in_all_map_positions(self):
        from PIL import ImageChops
        profile = nw.editor_defaults(mode="Map") | dict(walking=True, monsters=False,
                                                       labelAlpha=65, plateAlpha=82)
        for home in nw.SIDES:
            def preview(**edits):
                return grid_preview.render(profile | edits, 960, 540, home=home, guides=False)
            solid = preview()
            dashed = preview(walkLineStyle="dashed")
            dim = preview(walkLineAlpha=35)
            thin = preview(walkLineWidth=50)
            thick = preview(walkLineWidth=200)
            thick_dashed = preview(walkLineWidth=200, walkLineStyle="dashed")
            self.assertTrue(ImageChops.difference(solid, dashed).getbbox(), home)
            self.assertTrue(ImageChops.difference(solid, dim).getbbox(), home)
            self.assertTrue(ImageChops.difference(solid, thin).getbbox(), home)
            self.assertTrue(ImageChops.difference(solid, thick).getbbox(), home)
            self.assertTrue(ImageChops.difference(dashed, thick_dashed).getbbox(), home)
            # Include the entire plate, even where it replaces a route.
            mask = ImageChops.difference(solid, preview(labels=False)).convert("L")
            self.assertTrue(mask.getbbox(), home)
            for image in (dashed, dim, thin, thick, thick_dashed):
                delta = ImageChops.difference(solid, image).convert("L")
                self.assertIsNone(ImageChops.darker(mask, delta).getbbox(), home)

    def test_unchecking_boss_reaches_each_renderer(self):
        for mode, walk in (("Map", True), ("Map", False), ("Full", False),
                           ("Head", False), ("Feet", False)):
            source, _ = profiles.source("zhCN", mode, walking=walk)
            profile = nw.editor_defaults(mode=mode) | dict(walking=walk)
            for target in nw.NAMED_BOSSES:
                hidden = [i for i in profile["hidden"] if i != target]
                ui = pixel_editor.specialize(nw, source, nw.effective(profile | dict(hidden=hidden)))
                words = ui.split("static const uint omitted[6]={")[1].split("};")[0]
                mask = sum(int(v.rstrip("u")) << (32*j) for j, v in enumerate(words.split(",")))
                self.assertEqual(mask, sum(1 << i for i in hidden))

    def test_quest_filters_are_independent_in_every_layout(self):
        for mode, walk in (("Map", True), ("Map", False), ("Full", False),
                           ("Head", False), ("Feet", False)):
            source, _ = profiles.source("zhCN", mode, walking=walk)
            for hidden, colored in ((146, 147), (147, 146), (148, 149), (149, 148), (156, 149)):
                with self.subTest(mode=mode, walking=walk, hidden=hidden):
                    profile = nw.settings(dict(mode=mode, walking=walk, hidden=[hidden],
                                               targetColors={str(colored): "#FF1030"}))
                    ui = pixel_editor.specialize(nw, source, nw.effective(profile))
                    words = ui.split("static const uint omitted[6]={")[1].split("};")[0]
                    mask = int(words.split(",")[4].rstrip("u"))
                    self.assertEqual(mask & sum(1 << (i-128) for i in (146, 147, 148, 149, 156)),
                                     1 << (hidden-128))
                    self.assertIn(f"if(t.id=={colored}u)", ui)

    def test_same_loose_resources_for_corresponding_profiles(self):
        for lang in nw.LANGS:
            for monsters in (True, False):
                profile = nw.editor_defaults(lang, "Map") | dict(monsters=monsters)
                self.assertEqual(nw.planned_files(profile),
                                 nw.planned_files(profile | dict(walking=True)))
        for mode in ("Full", "Feet", "Head"):
            p = nw.editor_defaults(mode=mode)
            self.assertEqual(nw.effective(p), nw.effective(nw.settings(p | dict(walking=True))))
            with self.assertRaises(ValueError):
                profiles.source("zhCN", mode, walking=True)

    def test_no_mixed_renderer_or_duplicate_art(self):
        for lang in nw.LANGS:
            fly, art = profiles.source(lang, "Map")
            walk, other = profiles.source(lang, "Map", walking=True)
            self.assertEqual(art, other)
            self.assertIn("markerDistance(", fly)
            self.assertNotIn("walkInk(", fly)
            self.assertIn("walkInk(", walk)
            self.assertNotIn("markerDistance(", walk)
            for anchor in ("float3 accentFor(", "float textCoverage(", "uint mapCaptionMask("):
                self.assertEqual(fly.count(anchor), 1)
                self.assertEqual(walk.count(anchor), 1)

    def test_walking_changes_only_the_navigation_compiler(self):
        # Exercise the real serialized templates, including the no-monster form.
        with ZipFile(nw.ASSETS / "render.zip") as archive:
            for monsters in (True, False):
                s = nw.effective(nw.editor_defaults(mode="Map") | dict(
                    walking=True, monsters=monsters, arrowTint=True, markerShape="circle",
                    outline=True, targetColors={"102":"#FF1030"}, navRight=False))
                widths = archive.read("pixel/zhCN/widths.hlsli").decode()
                with mock.patch.object(portable, "assemble", side_effect=lambda blob, ir, *_: ir):
                    code = portable.compile_bin(archive, s, widths, Path(), nw.ASSETS)
                self.assertIn(b"walkGrid", code)
                self.assertIn(b"portalBox", code)
                self.assertIn(b"portalSpan", code)
                self.assertIn(b"forestNodes", code)
                self.assertIn(b"forestRooms", code)
                sizes = re.findall(rb" constant \[(\d+) x i32\]", code)
                # Reserve 8 KiB of the project's 64 KiB table budget for
                # driver layout differences. Count the complete linked BIN.
                self.assertLessEqual(sum(map(int, sizes)) * 4, 56 * 1024)
                self.assertNotIn(portable.CAPTION_W, code)
                self.assertNotIn(portable.OPTIONS, code)
                self.assertNotIn(portable.TITLES, code)
                orig = archive.read("bin_full.ll" if monsters else "bin_only.ll")
                self.assertNotIn(b"walkGrid", orig)
                self.assertNotIn(b"portalBox", orig)
                self.assertNotIn(b"forestNodes", orig)
                self.assertNotIn(b"forestRooms", orig)
                t = profiles.source("zhCN", "Map", walking=True)[0]
                ui = pixel_editor.specialize(nw, t, s)
                self.assertIn("captionInk(t.id,r,tint)", ui)
                self.assertIn("if(t.id==102u)", ui)
                self.assertNotIn("markerDistance(", ui)
