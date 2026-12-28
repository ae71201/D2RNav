"""Map-only walking specialization and the 4.4.0 output contract."""
from pathlib import Path
import re
from unittest import TestCase, mock
from zipfile import ZipFile

from tools.bin_full.compute import portable
from tools.display import navwatch as nw, pixel_editor
from tools.pixel import profiles


class WalkingMode(TestCase):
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
                self.assertIn(b"forestNodes", code)
                self.assertIn(b"forestRooms", code)
                sizes = re.findall(rb" constant \[(\d+) x i32\]", code)
                self.assertLess(sum(map(int, sizes)) * 4, 64 * 1024)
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
