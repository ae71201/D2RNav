"""Local, developer-only editor. No installation, game process or network services."""
import argparse
from base64 import b64encode
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import secrets
import sys
import threading
import webbrowser

import compiler
import edge_bounds
import exporter
import render
import styles
import translations
import typeface

WEB = styles.HERE / "web"
TOKEN = secrets.token_urlsafe(32)
WORKERS = threading.BoundedSemaphore(2)
MAX_BODY = 65536
# Up to 14 independent sets of 160 labels, each up to 40 Unicode characters.
MAX_PROFILE = 512 * 1024


def setup():
    offsets = [edge_bounds.offset_limits({"rangeX": n, "rangeY": n})
               for n in range(edge_bounds.RANGE[0], edge_bounds.RANGE[1] + 1)]
    frames = {f"{w}x{h}": edge_bounds.geometry(styles.EDGE_DEFAULTS, w, h)
              for w, h in styles.RESOLUTIONS}
    return dict(defaults={m: styles.defaults(m) for m in styles.MODES},
                limits={m: styles.limits(m) for m in styles.MODES},
                sources={m: exporter.info(m) for m in styles.MODES},
                choices=styles.CHOICES, names=styles.NAMES, fonts=typeface.fonts(),
                locales=styles.LOCALIZED, profileLimit=MAX_PROFILE,
                korean=dict(locale=styles.KOREAN, names=styles.KO_NAMES, font=typeface.KOREAN_FONT,
                            title=typeface.KOREAN_NAME, available=typeface.korean_available()),
                translationKeys=translations.keys(), translationBytes=translations.MAX_BYTES,
                glyphLimit=typeface.MAX_GLYPHS, nameLimit=typeface.MAX_CHARS,
                fixedGlyphLimit=typeface.LEGACY_GLYPHS,
                sizes=styles.RESOLUTIONS, margin=styles.GUTTER, offsets=offsets, frames=frames,
                cell=styles.CELL, capacity=styles.CAPACITY,
                categories=[styles.category(i) for i in range(len(styles.NAMES))],
                samples=[i for i, _, _ in render.SHOWCASE], demoBoss=styles.DEMO_BOSS,
                arrived=[i for i, x, y in render.SHOWCASE if x*x + y*y <= 16])


def preview(request):
    style, scene, size = request["style"], request["scene"], request["size"]
    tier = request["tier"]
    if (scene not in render.SCENES or not isinstance(size, list) or tuple(size) not in styles.RESOLUTIONS
            or any(type(v) is not int for v in size) or tier not in ("quick", "full")):
        raise ValueError("无效的场景、分辨率或渲染方式")
    mode = style["mode"]
    # The short atlas contains precisely the captions in this input.
    # The full atlas always renders again before a ZIP is sent.
    active = set(render.capture(mode, scene)[1024:1032]) - {0} if tier == "quick" else None
    code = compiler.compile_style(style, active=active)
    picture = render.render_frame(code, mode, scene, *size, background=request["background"])
    # Send the same measured advances used by the panel shader for drag hit testing.
    widths = {}
    if mode != "edge" and style["showText"] and style["textAlpha"]:
        names = styles.validate(style)
        if typeface.adaptive_text(names, style):
            import adaptive
            measured = adaptive.widths(names, style)
            widths = {target: measured[target] for target, _, _ in render.SHOWCASE}
    return picture, sha256(code).hexdigest(), widths


class Handler(BaseHTTPRequestHandler):
    server_version = "D2RNavDisplay"
    protocol_version = "HTTP/1.0"

    def send_data(self, data, mime, status=200, **headers):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy",
                         "default-src 'none'; style-src 'self' 'unsafe-inline'; script-src 'self'; "
                         "img-src 'self' blob: data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")
        for key, value in headers.items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(data)

    def json_data(self, value, status=200):
        self.send_data(json.dumps(value, ensure_ascii=False).encode("utf-8", errors="replace"),
                       "application/json; charset=utf-8", status)

    def allowed(self):
        return self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"

    def do_GET(self):
        if not self.allowed():
            return self.send_error(403)
        if self.path == "/":
            data = (WEB/"index.html").read_bytes().replace(b"__TOKEN__", TOKEN.encode())
            return self.send_data(data, "text/html; charset=utf-8")
        if self.path in ("/app.js", "/targets.js", "/style.css", "/targets.css"):
            mime = "text/javascript" if self.path.endswith(".js") else "text/css"
            return self.send_data((WEB/self.path[1:]).read_bytes(), mime+"; charset=utf-8")
        self.send_error(404)

    def do_POST(self):
        if (not self.allowed() or self.headers.get("X-Display") != TOKEN or
                self.headers.get("Origin") not in (None, f"http://127.0.0.1:{self.server.server_port}") or
                self.headers.get_content_type() != "application/json"):
            return self.send_error(403)
        try:
            length = int(self.headers.get("Content-Length", "-1"))
            limits = {"/translations": translations.MAX_BYTES, "/import": 2*MAX_PROFILE+64,
                      "/preview": MAX_PROFILE, "/export": MAX_PROFILE}
            limit = limits.get(self.path, MAX_BODY)
            if not 0 < length <= limit:
                return self.send_error(413)
            with WORKERS:
                data = self.rfile.read(length)
                if self.path == "/translations":
                    return self.json_data(translations.read(data.decode("utf-8-sig")))
                request = styles.strict_json(data)
                if self.path == "/setup":
                    return self.json_data(setup())
                if self.path == "/import":
                    if not isinstance(request, dict) or not isinstance(request.get("json"), str):
                        raise ValueError("需要显示配置 JSON")
                    if len(request["json"].encode("utf-8")) > MAX_PROFILE:
                        return self.send_error(413)
                    doc = styles.imported(styles.strict_json(request["json"].lstrip("\ufeff")))
                    names = styles.validate(doc)
                    typeface.atlas(names, doc, doc["mode"])
                    return self.json_data(doc)
                if self.path == "/preview":
                    image, digest, widths = preview(request)
                    return self.send_data(image, "image/png", **{"X-Display-PS": digest,
                                          "X-Display-Widths": json.dumps(widths)})
                if self.path == "/export":
                    style = request["style"]
                    code = compiler.compile_style(style)
                    if request["digest"] != sha256(code).hexdigest():
                        raise ValueError("完整预览与导出版本不一致，请重新预览")
                    data = exporter.package(style["mode"], code)
                    report = exporter.verify(style["mode"], data)
                    # Return one verifiable document. The browser checks the
                    # ZIP bytes before offering the user a local download.
                    return self.json_data({"report": report, "zip": b64encode(data).decode("ascii")})
            self.send_error(404)
        except (ConnectionError, TimeoutError):
            pass
        except (ValueError, TypeError, KeyError, RecursionError) as e:
            self.json_data({"error": str(e)[:1600]}, 400)
        except Exception as e:
            self.json_data({"error": str(e)[:1600]}, 500)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    try:
        compiler.d3dcompile.require_compiler()
    except ValueError as exc:
        sys.exit(str(exc))
    for mode in styles.MODES:
        exporter.info(mode)
    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        url = f"http://127.0.0.1:{server.server_port}/"
        print(f"D2RNav Display   {url}   Ctrl+C to stop", flush=True)
        if not args.no_browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            render.close()


if __name__ == "__main__":
    main()
