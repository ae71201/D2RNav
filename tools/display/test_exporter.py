"""Exercise display-only packaging without the shader compiler or GPU."""
from io import BytesIO
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import exporter
import nav


def flipped(data, offset):
    out = bytearray(data)
    out[offset] ^= 1
    return bytes(out)


class ExportTests(unittest.TestCase):
    def test_official_roundtrip(self):
        for mode, name in nav.MODES.items():
            with self.subTest(mode=mode):
                code = exporter.original(mode)
                self.assertEqual(code[:4], b"DXBC")
                result = exporter.package(mode, code)
                self.assertTrue(result == (nav.PACKAGES / f"{name}.zip").read_bytes())
                info = exporter.verify(mode, result)
                self.assertEqual(info, exporter.info(mode))
                self.assertEqual(info["psSha256"], nav.digest(code))
                self.assertEqual(info["changedFiles"], [])
                self.assertEqual(info["fileCount"], 129)

    def test_length_change_does_not_touch_other_files(self):
        # The panel layouts have the same bindings but different PS sizes.
        for mode, other in (("head", "feet"), ("feet", "head")):
            code = exporter.original(other)
            custom = exporter.package(mode, code)
            info = exporter.verify(mode, custom)
            self.assertEqual(info["changedFiles"], [nav.PS])
            self.assertEqual(info["csSha256"], exporter.info(mode)["csSha256"])
            self.assertEqual(info["psSha256"], nav.digest(code))
            self.assertEqual(info["fileCount"], 129)
            self.assertEqual(info["name"], nav.MODES[mode])

    def test_untrusted_release_copies(self):
        with TemporaryDirectory() as tmp:
            manifest = (nav.PACKAGES / "manifest.json").read_bytes()
            archive = (nav.PACKAGES / "D2RNavEdge.zip").read_bytes()
            copy = Path(tmp)
            with patch.object(nav, "PACKAGES", copy):
                (copy / "manifest.json").write_bytes(manifest)
                (copy / "D2RNavEdge.zip").write_bytes(flipped(archive, 100))
                with self.assertRaisesRegex(ValueError, "differs from"):
                    exporter.original("edge")
                (copy / "manifest.json").write_bytes(manifest + b" ")
                with self.assertRaisesRegex(ValueError, "manifest"):
                    exporter.info("edge")
        with self.assertRaises(ValueError):
            exporter.original("../")

    def test_bad_bytecode(self):
        code = exporter.original("edge")
        rdef = struct.unpack_from("<I", code, 32)[0] + 8
        register = rdef + struct.unpack_from("<I", code, rdef + 12)[0] + 20
        shex = code.index(b"SHEX")
        for fault in (code[:8], code[:-1], flipped(code, 32), flipped(code, shex+8),
                      flipped(code, register), flipped(code, code.index(b"OSGN")+16)):
            with self.assertRaises(ValueError):
                exporter.package("edge", fault)

    def test_no_extras_or_changed_payloads(self):
        folder = nav.prefix("head")
        files = nav.read_zip(nav.PACKAGES / "D2RNavHead.zip", folder)

        def rejected(changes):
            data = BytesIO()
            with ZipFile(data, "w") as out:
                for key, value in sorted((files | changes).items()):
                    if value is not None:
                        out.writestr(folder + key, value)
            with self.assertRaises(ValueError):
                exporter.verify("head", data.getvalue())

        rejected({"tools/display/config.json": b"{}"})
        rejected({"modinfo.json": None})
        rejected({"modinfo.json": flipped(files["modinfo.json"], 3)})
        rejected({nav.CS: flipped(files[nav.CS], -1)})
        # A binding word, an envelope length and a non-length header byte.
        for offset in (files[nav.PS].index(b"DXBC") - 48, 24, 8):
            rejected({nav.PS: flipped(files[nav.PS], offset)})
        with self.assertRaises(ValueError):
            exporter.verify("feet", b"corrupted")


if __name__ == "__main__":
    unittest.main()
