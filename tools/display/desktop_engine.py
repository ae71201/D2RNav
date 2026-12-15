"""Offline generation shared by the native window and the portable verification command."""
from __future__ import annotations

from hashlib import sha256
from io import BytesIO
import json

import adaptive
import compiler
from desktop_common import base_names, switch_language, write_output
import edge_bounds
import exporter
import nav
import render
import styles
import typeface


SAMPLES = {i for i, _, _ in render.SHOWCASE}


def bounds(s, width, height):
    """Return centre and half sizes in actual pixels, plus the Edge handle padding."""
    if s["mode"] == "edge":
        x, y, rx, ry = edge_bounds.geometry(s, width, height)
        scale = min(2.5, max(.8, height / 1080))
        return x, y, rx, ry, 14*scale
    visible = [i for i, x, y in render.SHOWCASE if i not in s["hidden"]
               and not (s["hideArrived"] and x*x+y*y <= 16)]
    cols = s["columns"]
    rows = (len(visible)+cols-1)//cols
    sx, sy = s["scale"]/100*width/1920, s["scale"]/100*height/1080
    pitch = styles.CELL[1]+s["gapY"]
    cx = width * s["x"]/1000
    cy = height*s["y"]/1000-max(0,rows-2)*pitch*sy/2
    if not rows:
        return cx, cy, 0, 0, 0
    widest = min(cols, len(visible))
    span = styles.CELL[0]*widest+s["gapX"]*(widest-1)
    names = [s["labels"].get(str(i),name) for i,name in enumerate(base_names(s))]
    if s["showText"] and s["textAlpha"] and typeface.adaptive_text(names,s):
        sizes = adaptive.widths(names,s)
        extra = 12+(28 if s["showMarker"] and s["markerAlpha"] else 0)
        cap = 2*(1920*min(s["x"],1000-s["x"])/1000-styles.GUTTER)/(s["scale"]/100)
        span = 0
        for i in range(0,len(visible),cols):
            row = visible[i:i+cols]
            natural = sum(sizes[j]+extra for j in row) + s["gapX"]*(len(row)-1)
            span = max(span,min(cap,natural))
    return cx, cy, (span/2+6)*sx, ((pitch*rows-s["gapY"])/2+6)*sy, 0


def preview(style, size):
    code = compiler.compile_style(style, active=SAMPLES)
    image = render.render_rgb(code, style["mode"], "showcase", *size)
    return image


def generate(style, size):
    """Verify the complete atlas against both the preview and final packaged PS."""
    mode = style["mode"]
    code = compiler.compile_style(style)
    image = render.render_rgb(code, mode, "showcase", *size)
    data = exporter.package(mode, code)
    report = exporter.verify(mode, data)
    if report["psSha256"] != nav.digest(code) or report["csSha256"] != exporter.info(mode)["csSha256"]:
        raise ValueError("显示程序或计算内核校验失败")
    if image.tobytes() != preview(style, size).tobytes():
        raise ValueError("完整字库与当前预览结果不一致，已停止导出")
    return image, data, report


def png_bytes(image):
    buffer = BytesIO()
    image.save(buffer, "PNG", compress_level=2)
    return buffer.getvalue()


def verify_all(report_path):
    """Check a detached copy without needing a project, a game or a GUI session."""
    results = []
    for mode in styles.MODES:
        for lang in (styles.COMPACT, *styles.LOCALIZED):
            style = styles.defaults(mode)
            if lang == styles.KOREAN and not typeface.korean_available():
                results.append(dict(mode=mode,locale=lang,skipped="Missing Windows Malgun Gothic"))
                continue
            switch_language(style, lang)
            size = (1280,720)
            image, raw, info = generate(style, size)
            _, actual = exporter._pixel(mode,raw)
            restored = render.render_rgb(actual,mode,"showcase",*size)
            if restored.tobytes()!=image.tobytes():
                raise ValueError(f"{mode} {lang} 回读与预览不一致")
            results.append(dict(mode=mode,locale=lang,preview=sha256(image.tobytes()).hexdigest(),**info))
    write_output(report_path, (json.dumps(results,indent=2)+"\n").encode())
