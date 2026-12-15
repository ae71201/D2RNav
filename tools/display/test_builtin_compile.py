"""The portable runtime must not need FXC, MSVC or a working source checkout."""
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import compiler
import d3dcompile
import exporter
import nav
import render
import styles


class BuiltinCompileTests(unittest.TestCase):
    def test_expansion_is_limited_to_bundled_resources(self):
        for name in ("../local.hlsli", "C:/other.hlsli", "settings.hlsli", "overlay.hlsl"):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "未知或循环"):
                compiler._source("edge", f'#include "{name}"', "")

    def test_bad_source_reports_diagnostics(self):
        with self.assertRaisesRegex(ValueError, "显示着色器编译失败"):
            d3dcompile.compile_resolve("not valid HLSL")

    def test_no_compiler_process(self):
        with patch.object(compiler, "FXC", Path("missing.exe")), \
                patch("subprocess.Popen", side_effect=AssertionError("unexpected process")):
            compiler._compile.cache_clear()
            style = dict(styles.defaults("feet"), locale="enUS", labels={"20": "The Tower"})
            code = compiler.compile_style(style)
            package = exporter.package("feet", code)
            report = exporter.verify("feet", package)
            self.assertEqual(report["psSha256"], nav.digest(code))
            self.assertEqual(report["csSha256"], exporter.info("feet")["csSha256"])
            self.assertEqual(report["changedFiles"], [nav.PS])

    def test_frozen_preview_uses_only_embedded_worker(self):
        with TemporaryDirectory() as tmp, patch.object(sys, "frozen", True, create=True), \
                patch.object(render, "HERE", Path(tmp)), patch.object(render, "_worker", None), \
                patch.object(render, "_compile", side_effect=AssertionError("unexpected build")), \
                patch("subprocess.Popen") as launch, patch.dict(os.environ, {"D2RNAV_DISPLAY_WARP": "1"}):
            with self.assertRaisesRegex(RuntimeError, "预览资源"):
                render._start()
            launch.assert_not_called()
            worker = render.HERE / "offscreen.exe"
            scenes = render.HERE / "scenes"
            worker.touch()
            scenes.mkdir()
            (scenes / "backdrop.hlsl").touch()
            self.assertIs(render._start(), launch.return_value)
            self.assertIs(render._start(), launch.return_value)
            launch.assert_called_once()
            self.assertEqual(launch.call_args.args[0], [worker, "warp"])
            self.assertEqual(launch.call_args.kwargs["cwd"], scenes)
            self.assertTrue(launch.call_args.kwargs["creationflags"])


if __name__ == "__main__":
    unittest.main()
