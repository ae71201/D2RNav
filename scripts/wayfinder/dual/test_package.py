"""Read-only regression checks for the dual release assembler."""

from copy import deepcopy
from io import BytesIO
import json
from pathlib import Path
import sys
import unittest
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from scripts.wayfinder.dual import package as pkg, pso, verify


class AssemblyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest, cls.base = pkg.validated_core()
        cls.seed = pkg.resources(pkg.SEED, cls.base)
        cls.hd = pkg.resources(pkg.HD, cls.base)

    def test_release_paths_are_isolated(self):
        self.assertEqual(pkg.VARIANTS, ("D2RNavP", "D2RNavM"))
        self.assertEqual(pkg.OUT, pkg.build.ARTIFACTS / "WayfinderDual2")
        self.assertEqual((pso.OUT, verify.OUT), (pkg.OUT / "pso", pkg.OUT))
        for stages in pkg.GRAPHICS.values():
            self.assertTrue(all(path.is_relative_to(pkg.OUT) for path in stages.values()))

    def test_particle_acceptance_uses_current_guide_counts(self):
        self.assertEqual(verify.check_particle_frames(
            {"checked_guides": 288, "identical_stock": 56}, "720"), 344)
        for bad in ({"identical_t3": 288, "identical_stock": 56},
                    {"checked_guides": 287, "identical_stock": 56},
                    {"checked_guides": 288, "identical_stock": 55}):
            with self.assertRaises(ValueError):
                verify.check_particle_frames(bad, "1080")

    def test_variants_retain_the_same_core(self):
        self.assertEqual((len(self.seed), len(self.hd)), (142, 143))
        self.assertEqual(set(self.seed) & set(self.hd), set(self.base) | {"modinfo.json"})
        identical = {k for k in self.base if self.seed[k] == self.hd[k] == self.base[k]}
        self.assertEqual(len(identical), 129)
        self.assertTrue({pkg.BIN, pkg.GRID} <= identical)
        for name, files in ((pkg.SEED, self.seed), (pkg.HD, self.hd)):
            self.assertEqual(set(files) - set(self.base), pkg.ASSETS[name] | {"modinfo.json"})
            self.assertEqual(json.loads(files["modinfo.json"]), {"name": name, "savepath": "../"})
            for key in set(self.base) - identical:
                self.assertTrue(key.startswith(pkg.PLAYER))
                doc = json.loads(files[key])
                lamps = [c for c in pkg.components(doc) if c.get("radius") == 47.625]
                self.assertEqual([c["name"] for c in lamps], ["wayfinder_origin"])
                effect = pkg.EFFECT[name]
                self.assertEqual(sum(c.get("filename") == effect for c in pkg.components(doc)), 1)
                self.assertEqual(doc["dependencies"]["particles"].count({"path": effect}), 1)

    def test_duplicate_marker_and_stale_dependencies_rejected(self):
        key = pkg.PLAYER + "warlock.json"
        doc = json.loads(self.seed[key])
        duplicate = deepcopy(doc)
        lamp = next(c for c in pkg.components(duplicate) if c.get("radius") == 47.625)
        duplicate["entities"][0]["components"].append(lamp)
        doc["dependencies"]["particles"].append({"path": pkg.EFFECT[pkg.HD]})
        for broken in (duplicate, doc):
            with self.assertRaises(ValueError):
                pkg.merge_player(self.base[key], json.dumps(broken), pkg.EFFECT[pkg.SEED])

    def test_map_and_waypoint_dependencies_required(self):
        for folder in ("data/hd/env/special/", "data/hd/objects/waypoint_portals/"):
            files = self.base.copy()
            del files[next(k for k in files if k.startswith(folder))]
            with self.assertRaises(ValueError):
                pkg.check_maps(files)

    def test_stale_or_failed_validation_rejected(self):
        validation = pkg.read_json(pkg.CORE / "validation.json")
        compat = pkg.read_json(pkg.CORE / "compatibility.json")
        failed = deepcopy(compat)
        failed["adapters"]["intel"]["failures"] = 1
        for result in (failed, dict(compat, shader="stale"), dict(compat, threads=[8, 4, 16])):
            with self.assertRaises(ValueError):
                pkg.check_reports(self.manifest, validation, result)
        with self.assertRaises(ValueError):
            pkg.check_reports(self.manifest, dict(validation, archive="stale"), compat)

    def test_archive_verification_rejects_extras_and_mismatches(self):
        archive = BytesIO()
        prefix = "mods/test/test.mpq/"
        with ZipFile(archive, "w") as z:
            z.writestr(prefix + "data/a", b"sample")
        expected = {"data/a": pkg.build.digest(b"sample")}
        pkg.verify_members(archive, prefix, expected)
        with self.assertRaises(ValueError):
            pkg.verify_members(archive, prefix, {"data/a": pkg.build.digest(b"changed")})
        with ZipFile(archive, "a") as z:
            z.writestr(prefix + "debug.json", b"{}")
        with self.assertRaises(ValueError):
            pkg.verify_members(archive, prefix, expected)


if __name__ == "__main__":
    unittest.main()
