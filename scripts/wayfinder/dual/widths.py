"""HD15 transport geometry, independent of the captured map/seed distribution.

Run with Python + numpy. The sweep checks all 240 data and 48 tile cells, even
when no published packet uses an upper slot. Input is the active viewport.
UI dimensions are independent of Scene.Load. See widths.json for assumptions.
"""
from hashlib import sha256
import json
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent
OUT = HERE.parents[2] / "artifacts/WayfinderDual2/transport"
WIDTH = np.arange(320, 4097, dtype=np.int64)
PHASE = (0., .25, .45, .5)
COMMON = """
320x180 374x210 375x211 384x216 400x225 426x240 448x252 480x270 499x281 500x281 501x282
512x288 568x320 640x360 640x480 720x405 768x432
800x450 800x480 800x600 854x480 960x540 960x544 1024x576 1024x600 1024x768
1137x641 1152x648 1152x864 1200x675 1235x748 1279x719 1280x720 1280x800
1280x960 1280x1024 1281x721 1360x768 1365x767 1366x768 1440x810 1440x900
1457x819 1536x864 1600x900 1600x1200 1601x901 1680x1050 1728x972 1919x1079
1920x1080 1920x1200 1921x1081 2048x1152 2048x1536 2256x1504 2303x1295
2304x1296 2559x1439 2560x1080 2560x1440 2560x1600 2880x1620 2880x1800
3200x1800 3440x1440 3840x1080 3840x1600 3840x2160 3841x2161 4095x2303
4096x2160 5120x1440 5120x2160 5120x2880 7680x4320 1080x1920 1080x2400
"""
SCALES = np.array(sorted({*range(25, 201), 100/3, 200/3, 50.5, 66.6, 77.7}))
COL = np.arange(288)


def runs(values, failed):
    """Inclusive ranges of tested inputs, not interpolated measurements."""
    cut = np.flatnonzero(np.diff(np.r_[False, failed, False])).reshape(-1, 2)
    return [[values[lo].item(), values[hi-1].item()] for lo, hi in cut]


def carrier(size, x_axis):
    # signal.hlsl writes floor(q). trace.hlsl reads floor(signalUV * size).
    # Use exact rational camera and viewport math here. At >=2.65 px/cell
    # the extra +/-.31 probes stay in the same cell (.19*2.65 > .5).
    if x_axis:
        # 780/1920=1300/3200, 6/1920=10/3200 in the <500 branch.
        small = size[:, None] < 500
        base, step, den, n = np.where(small, 1300, 1390), np.where(small, 10, 7), 3200, 60
    else:
        base, step, den, n = 0, 1, 240, 4
    index = np.arange(n)
    mid = (2 * base + (2*index + 1)*step) * size[:, None] // (2*den)
    cell = ((2 * mid + 1)*den - 2*base*size[:, None]) // (2*step*size[:, None])
    return (cell == index).sum(axis=1)


def coverage(sw, sh, dw, dh, left=0, top=0, view_x=0, view_w=None):
    """Minimum own-cell interpolation margin over 288 columns.

    sw,sh are active resolve dimensions. dw,dh are active image dimensions
    after resampling, not the full texture including bars. left/top position
    the image in Scene. view_x/view_w specify the decoder's assumed X range.
    """
    # Pixel centers in [edge0, edge1). An integer ceil is exact at ties.
    edge = ((16 + np.arange(289))*sw[:, None] + 159) // 320
    vw = dw if view_w is None else np.full_like(dw, view_w)
    dest = (2*COL + 33)*vw[:, None] // 640 + view_x - left
    x = (dest + .5) * sw[:, None] / dw[:, None] - .5
    # For consecutive pixel indices [a,b), the bilinear weight on the
    # interval is clamp(min(x-a+1,b-x),0,1). Its minimum over [-p,p] is
    # obtained at an endpoint. An out-of-viewport Load has zero signal.
    margin = np.minimum(x - edge[:, :-1] + 1., edge[:, 1:] - x)
    margin[(dest < 0) | (dest >= dw[:, None]) | (np.diff(edge) < 1)] = 0.
    # (row + .5)*1080 / sh < 2 || row == 0
    rows = np.maximum(1, (sh + 269) // 540)
    y = rows - (.5 * sh / dh - .5)
    y[(rows == 0) | (top > 0)] = 0.
    return (margin.min(axis=1), margin[:, 72:76].min(axis=1),
            margin[:, 72:74].min(axis=1), y, rows)


def cleanup(sw, sh, dw, dh, rows, probe_margin, p):
    """Possible raw carrier weight left at the first uncorrected texel.

    Test the first retained row and the chroma estimate's source row, then
    each horizontal edge with/without the wings. This is an exposure bound,
    not observed output brightness. UI and Scene have matching active sizes.
    """
    # If the two header colors are still strong at the probe, the shader
    # cleans to 8 instead of 3.6. Worst spill can occur just *before* the
    # switch, not necessarily at the endpoint with maximum vertical bleed.
    # Use a lower bound on horizontal contrast, hence an upper bound on the
    # bleed allowed while the shorter correction remains possible.
    # Last row covered by the short strip, excluding the primary data row.
    probe = np.maximum(1, (dh+149)//300 - 1)
    min_signal = (.55 - .006) * (2*np.clip(probe_margin - p, 0., 1.) - 1)
    cutoff = .023 / np.maximum(min_signal, 1e-10)

    def extent(j):
        return rows + .5 - (j + .5)*sh/dh

    start_short = np.where(cutoff < 1., np.maximum(-p, extent(probe) - cutoff), -p)

    def spill_limit(short_j, long_j):
        short = np.where(start_short <= p + 1e-10, extent(short_j) - start_short, 0.)
        long = extent(long_j) + p
        return np.clip(np.maximum(short, long), 0., 1.)

    after_strip = spill_limit((dh+149)//300, (2*dh+134)//270)
    in_estimate = spill_limit(np.maximum(2, (dh+299)//300), np.maximum(2, (dh+134)//135))
    # Logical x in [521,1543) and abs(u-.5)<.454. Use physical pixel
    # centers for both the outer gate and the measured signal.
    outer_left = (23*dw + 250)//500
    outer_right = (477*dw + 249)//500
    left = np.maximum((521*dw + 959)//1920, outer_left)
    right = np.minimum((1543*dw + 959)//1920, outer_right)
    spill = np.zeros(len(sw))
    for first, last, lo, hi in ((88, 256, left, right),
                                (16, 304, outer_left, outer_right)):
        a, b = (first*sw + 159)//320, (last*sw + 159)//320
        spill = np.maximum(spill, (lo - .5)*sw/dw + .5 + p - a)
        spill = np.maximum(spill, b - ((hi + .5)*sw/dw - .5 - p))
    return {"beyond_rows": after_strip, "in_estimate": in_estimate,
            "beyond_sides": np.clip(spill, 0., 1.)}


def evaluate(sw, sh, dw, dh, **viewport):
    sw, sh, dw, dh = [v.ravel() for v in np.broadcast_arrays(sw, sh, dw, dh)]
    cm, sync, probe, ym, rows = coverage(sw, sh, dw, dh, **viewport)
    physical = (carrier(sw, True) == 60) & (carrier(sh, False) == 4)
    safe = {}
    # Model neutral R=B=.278 outside the rows. Inside a row, any other
    # texel may have the opposite R/B endpoints, independent of the packet.
    for p in PHASE:
        y = np.clip(ym - p, 0., 1.)
        x = np.clip(sync - p, 0., 1.)
        contrast = (.55 - .006) / (.55 + .006) * (2*x - 1) * y
        safe[p] = physical & (cm - p > .5 + 1e-10) & (contrast > .135 + 1e-10)
    clean = {p: cleanup(sw, sh, dw, dh, rows, probe, p) for p in (0., .45)}
    return physical, rows, safe, clean


def scan(values, sw, sh, dw, dh, details=False):
    physical, rows, safe, clean = evaluate(sw, sh, dw, dh)
    result = dict(cases=len(values), t11_cell_loss=runs(values, ~physical),
                  no_line_written=runs(values, rows == 0))
    for p, ok in safe.items():
        entry = {"pass": int(ok.sum())}
        if np.any(ok):
            entry["first_pass"] = values[ok][0].item()
        if np.any(~ok):
            entry["last_unguaranteed"] = values[~ok][-1].item()
        if details or p in (0., .45):
            entry["unguaranteed"] = runs(values, ~ok)
        if p in clean:
            entry["potential_spill_on_pass"] = {
                name: int(np.sum((amount > 1e-10) & ok)) for name, amount in clean[p].items()}
            entry["max_spill_weight_on_pass"] = {
                name: round(float(amount[ok].max(initial=0.)), 6) for name, amount in clean[p].items()}
            if details:
                entry["spill_ranges"] = {
                    name: runs(values, (amount > 1e-10) & ok) for name, amount in clean[p].items()}
        result[str(p)] = entry
    return result


def example(sw, sh, dw, dh, **viewport):
    physical, rows, safe, clean = evaluate(sw, sh, dw, dh, **viewport)
    return dict(t11=bool(physical[0]), rows=int(rows[0]),
                pass_zero=bool(safe[0.][0]), pass_045=bool(safe[.45][0]),
                potential_spill_045={k: round(float(v[0]), 5) for k, v in clean[.45].items()})


def main():
    shader = HERE.parent / "hd"
    sources = ("signal.hlsl", "trace.hlsl", "packet.hlsli", "channel.hlsli",
               "chroma.hlsl", "map.hlsli")
    report = dict(
        source_sha256={f: sha256((shader/f).read_bytes()).hexdigest() for f in sources},
        scope=[
            "CPU geometry of HD15 T11 carrier, resolved row and Scene.Load. Not a game or GPU test.",
            "All 60x4 T11 cells and 288 logical columns including tiles are checked even if unused.",
            "Aligned pixel centers, exact rational cell edges, full particle coverage, no depth loss.",
            "One bilinear pass with clamped top. Phase p means every x/y offset in [-p,p] source pixels.",
            "Other columns may be opposite endpoint colors. Unwritten rows assumed R=B=.278.",
            "Passing guarantees field signs and >.135 header contrast within this model. Unguaranteed "
            "does not mean a particular packet fails. Raster precision near ties can differ.",
            "Spill is possible raw color contamination even with successful decode. Count once per "
            "passing size and per edge type. Not a claim of visible artifacts. No final color blending.",
            "Spill assumes equal active Scene/UI sizes, neutral uncovered rows, and centered sampling. "
            "Adaptive cleanup uses the first two symbols at max(1, ceil(3.6*h/1080-.5)-1), "
            "threshold .023 and "
            "reach 3.6 or 8. Bound covers both the switch and the phase endpoints. Horizontal cleanup "
            "extends seven logical pixels beyond the middle and 7.68 beyond each occupied wing.",
            "No temporal reconstruction, DLSS, sharpening, exposure, map icon recognition, overlay "
            "layout, game resolution whitelist or automatic selection of shader permutations.",
            "All ranges are inclusive endpoints in the tested sequence. 16:9 heights rounded half up.",
        ],
        sweep_width_16_9={}, manual_scale_pct={}, viewport={})
    height = (9*WIDTH + 8)//16
    native = scan(WIDTH, WIDTH, height, WIDTH, height)
    report["sweep_width_16_9"]["native"] = native
    for w, h in ((640, 360), (960, 540), (1280, 720), (1366, 768), (1600, 900),
                 (1919, 1079), (1920, 1080), (2560, 1440), (3840, 2160), (4096, 2304)):
        report["sweep_width_16_9"][f"{w}x{h}"] = scan(WIDTH, WIDTH, height, w, h)
    heights = np.arange(120, 4321)
    report["axis_checks"] = {
        "t11_bad_widths": runs(WIDTH, carrier(WIDTH, True) < 60),
        "t11_wide_cell_below_width": 500,
        "t11_bad_heights": runs(heights, carrier(heights, False) < 4),
        "first_row_guard_only": runs(heights, heights <= 270),
        "three_t11_probes_at_least": [1212, 636],
        "vertical_boundary_ties": heights[heights % 540 == 270].tolist(),
    }
    report["tested_percent"] = SCALES.tolist()
    for resolution in COMMON.split():
        w, h = map(int, resolution.split("x"))
        sw, sh = (np.floor(SCALES*n/100 + .5).astype(np.int64) for n in (w, h))
        result = scan(SCALES, sw, sh, w, h, details=True)
        result["native"] = example(w, h, w, h)
        result["direct_scene_no_intermediate_resampling"] = runs(
            SCALES, ~evaluate(sw, sh, sw, sh)[2][0.])
        report["manual_scale_pct"][resolution] = result
    # Scene is the sampling texture *before* blending UI. Post-compose bars
    # and resizing the UI texture alone do not change the transport addresses.
    for tag, active, texture in [
        ("pillarbox", (2560, 1440), (3440, 1440)),
        ("superwide", (2560, 1440), (5120, 1440)),
        ("one_column_each_side", (1918, 1080), (1920, 1080)),
        ("letterbox", (1024, 576), (1024, 768)),
        ("one_row_each_side", (1920, 1078), (1920, 1080)),
        ("windowbox", (1920, 1080), (2560, 1440)),
    ]:
        w, h = active
        full_w, full_h = texture
        l, t = (full_w - w)//2, (full_h - h)//2
        entry = {"active": active, "texture": texture, "bars_left_top": [l, t]}
        for label, vx, vw in (("identity", 0, full_w), ("view_x_corrected", l, w)):
            entry[label] = example(w, h, w, h, left=l, top=t, view_x=vx, view_w=vw)["pass_zero"]
        entry["after_compose"] = example(w, h, w, h)["pass_zero"]
        report["viewport"][tag] = entry
    report["viewport"]["ui_only"] = (
        "Scene.Load uses Scene dimensions, not UI dimensions. Independent UI resizing cannot change "
        "these addresses. Map detection and viewport clipping remain separate tests.")
    cases = [(426, 240, 1920, 1080), (480, 270, 1920, 1080),
             (640, 360, 1920, 1080), (853, 480, 1920, 1080), (960, 540, 1920, 1080),
             (1280, 720, 1920, 1080), (1440, 810, 1920, 1080), (1920, 1080, 3840, 2160),
             (1280, 720, 3840, 2160), (1920, 540, 3840, 1080), (2560, 720, 5120, 1440)]
    report["examples"] = {f"{w}x{h}_to_{ow}x{oh}": example(w, h, ow, oh) for w, h, ow, oh in cases}
    assert report["viewport"]["pillarbox"]["view_x_corrected"]
    assert not report["viewport"]["letterbox"]["view_x_corrected"]
    assert report["examples"]["1280x720_to_1920x1080"]["pass_045"]
    assert report["examples"]["426x240_to_1920x1080"]["pass_zero"]
    assert not report["manual_scale_pct"]["320x180"]["native"]["t11"]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "widths.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(len(WIDTH), "widths per sweep,", len(COMMON.split()), "outputs x", len(SCALES), "scales")
    for name, result in report["sweep_width_16_9"].items():
        print(name, "last unguaranteed widths", *(result[str(p)].get("last_unguaranteed") for p in PHASE))


if __name__ == "__main__":
    main()
