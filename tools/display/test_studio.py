"""Exercise the loopback UI protocol and re-render from the actual exported ZIP."""
import base64
import hashlib
import http.client
from io import BytesIO
import json
import threading
import unittest
from zipfile import Path as ZipPath, ZipFile

import exporter
import nav
import render
import studio
import styles
from scripts.wayfinder.compat.pso.check import Package


class LocalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = studio.ThreadingHTTPServer(("127.0.0.1", 0), studio.Handler)
        cls.addClassCleanup(render.close)
        cls.addClassCleanup(cls.server.server_close)
        cls.addClassCleanup(cls.server.shutdown)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    def call(self, endpoint, request, status=200, **extra):
        client = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=300)
        try:
            headers = {"X-Display": studio.TOKEN, "Content-Type": "application/json", **extra}
            client.request("POST", "/"+endpoint, json.dumps(request), headers)
            response = client.getresponse()
            body = response.read()
            self.assertEqual(response.status, status, body[:200])
            return response, body
        finally:
            client.close()

    def test_grid_settings(self):
        _, payload = self.call("setup", {})
        meta = json.loads(payload)
        for mode in styles.MODES:
            self.assertEqual(meta["defaults"][mode]["locale"], "sgCN")
        self.assertEqual(meta["samples"], [168, 20, 94, 167, 6, 1])
        self.assertEqual(meta["arrived"], [1])
        self.assertEqual(meta["names"][meta["demoBoss"]], "迪亚波罗")
        self.assertIn("Ruined Temple", meta["translationKeys"]["94"])
        self.assertEqual(meta["glyphLimit"], 320)
        self.assertEqual(meta["nameLimit"], 40)
        self.assertEqual(meta["fixedGlyphLimit"], 228)
        self.assertEqual([meta["categories"][i] for i in meta["samples"]],
                         ["boss", "quest", "quest", "waypoint", "normal", "normal"])
        self.assertEqual(meta["frames"]["1920x1080"], [962, 532, 428, 253])
        self.assertEqual(len(meta["frames"]), len(styles.RESOLUTIONS))
        low, high = meta["limits"]["edge"]["rangeX"]
        self.assertEqual(len(meta["offsets"]), high - low + 1)
        for i, entry in enumerate(meta["offsets"], low):
            self.assertEqual(entry, {key:list(pair) for key, pair in
                             styles.position_limits(dict(mode="edge", rangeX=i, rangeY=i)).items()})

    def test_translation_files(self):
        # Translation files and multi-language profiles have separate limits.
        records = [{"id": n, "Key": str(n), "enUS": "x"*250} for n in range(300)]
        records.append({"id": 94, "Key": "Forgotten Tower", "zhCN": "被遗忘的高塔"})
        _, body = self.call("translations", records)
        result = json.loads(body)
        self.assertEqual(result["total"], len(records))
        self.assertEqual(result["rows"], [dict(key="Forgotten Tower", ids=[20],
                                              values={"zhCN":"被遗忘的高塔"}, conflict=False)])
        self.call("import", records, 400)
        self.call("import", {"json":"x"*(studio.MAX_PROFILE+1)}, 413)
        self.call("translations", records, 403, **{"X-Display": ""})
        self.call("translations", styles.defaults("edge"), 400)

    def test_adaptive_drag_widths(self):
        view = dict(size=[1920,1080], tier="quick", scene="showcase", background="scene")
        base = styles.defaults("head")
        for changes in ({}, {"locale": "compact"}, {"locale": "compact", "autoWidth": True},
                        {"labels": {"20": "Forgotten Tower", "94": "遗忘之塔入口"}}):
            style = dict(base, **changes)
            response, _ = self.call("preview", dict(view, style=style))
            widths = json.loads(response.getheader("X-Display-Widths"))
            if changes == {"locale": "compact"}:
                self.assertEqual(widths, {})
            else:
                self.assertEqual(set(widths), {str(i) for i, _, _ in render.SHOWCASE})
                self.assertGreater(widths["20"], widths["167"])
                if "labels" in changes:
                    self.assertGreater(widths["94"], 80)

    def test_rejected_requests(self):
        self.call("setup", {}, 403, Origin="http://invalid.example")
        self.call("export", {}, 403, **{"X-Display": ""})
        self.call("import", {"json": '{"mode":"head","mode":"feet"}'}, 400)
        self.call("preview", dict(style=styles.defaults("edge"), tier="quick",
                  size=[1,1], scene="dense", background="flat"), 400)
        self.call("preview", dict(style=styles.defaults("edge"), tier="original",
                  size=[1920, 1080], scene="showcase", background="scene"), 400)
        self.call("export", {"style":styles.defaults("feet"),"digest":"wrong"}, 400)

    def test_legacy_edge_import(self):
        fields = ("rangeX", "rangeY", "offsetX", "offsetY")
        edge = dict(styles.defaults("edge"), boss="#FFE193", labels={"167": "WP"})
        self.assertEqual(tuple(edge[k] for k in fields), (100, 100, 0, 0))
        legacy = {k: v for k, v in edge.items() if k not in (*fields, "autoWidth")}
        with self.assertRaises(ValueError):
            styles.validate(legacy)
        _, result = self.call("import", {"json":json.dumps(legacy)})
        self.assertEqual(json.loads(result), edge)
        for key in fields:
            partial = edge.copy()
            del partial[key]
            self.call("import", {"json":json.dumps(partial)}, 400)
        self.call("import", {"json":json.dumps(edge | {"rangeY":0})}, 400)

    def test_roundtrip(self):
        for mode in styles.MODES:
            with self.subTest(mode=mode):
                style = styles.defaults(mode)
                if mode == "edge":
                    # An asymmetric frame and a non-zero offset must survive
                    # import, partial atlas compilation and final packaging.
                    style.update(rangeX=90, rangeY=110, offsetX=-12, offsetY=20)
                else:
                    style.update(columns=3, labels={"167":"WP"}, shadow=True, waypoint="#5BE6B1")
                _, imported = self.call("import", {"json":json.dumps(style)})
                self.assertEqual(json.loads(imported), style)
                view = dict(style=style, scene="showcase", size=[1920,1080], background="scene")
                _, quick = self.call("preview", dict(view, tier="quick"))
                response, full = self.call("preview", dict(view, tier="full"))
                self.assertEqual(hashlib.sha256(quick).digest(), hashlib.sha256(full).digest())
                _, payload = self.call("export", {"style":style, "digest":response.getheader("X-Display-PS")})
                result = json.loads(payload)
                data = base64.b64decode(result["zip"], validate=True)
                self.assertEqual(result["report"], exporter.verify(mode, data))
                with ZipFile(BytesIO(data)) as z:
                    ps = Package(ZipPath(z, nav.prefix(mode)+nav.PS))[0].code
                self.assertEqual(full, render.render_frame(ps,mode,"showcase",1920,1080,background="scene"))
                # Retain the previous independent capture check.
                view.update(scene="mixed", background="flat")
                _, mixed = self.call("preview", dict(view, tier="quick"))
                self.assertEqual(mixed, render.render_frame(ps,mode,"mixed",1920,1080,background="flat"))


if __name__ == "__main__":
    unittest.main()
