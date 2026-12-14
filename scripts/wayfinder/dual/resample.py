"""CPU transport A/B using identical WF1 publications before and after the HD row change.

Synthetic bilinear resampling of the resolved R-B line only. This is not DLSS
or a measurement of the game's post-processing order or actual internal size.
"""

from collections import Counter
from itertools import product
import json

import numpy as np

if __package__:
    from . import frames, wire
else:
    import frames
    import wire


OUT = frames.ART / "WayfinderDual2/transport"
PHASE = (-.45, -.25, 0., .25, .45)
FOCUS = (75, 76, 77, 78, 79, 80, 81, 82, 83, 100, 101, 102)
WIDTHS = (960, 1152, 1280, 1440, 1600, 1920, 2560)
BITS = np.arange(240)
SYNC = .135 * (.55 + .006) / (.55 - .006)


def centre(bit):
    """Mirror lineCentre from hd/packet.hlsli, in logical 1920-wide pixels."""
    col = np.select([bit < 120, bit < 192, bit < 240], [bit + 72, bit - 120, bit + 48], bit - 48)
    return 96. + (col + .5) * 6.


def line_bit(col):
    return np.select([col < 72, col < 192, col < 240], [col + 120, col - 72, col + 48], col - 48)


def lookup(src, dst, single, dx, dy):
    """Indices and bilinear weights of four neighbors at each decoder texel."""
    if single:
        reader_x, reader_y = centre(BITS), np.zeros(240)
    else:
        reader_x = 708. + (BITS % 120 + .5) * (3 if dst >= 1280 else 4.2)
        reader_y = BITS // 120
    # Compose uses Load(int(u * width), row). Map the destination texel
    # center back into the source, then impose a phase in source texels.
    sx = (np.floor(reader_x * dst / 1920.) + .5) * src / dst - .5 + dx
    sy = (reader_y + .5) * src / dst - .5 + dy
    for ix, iy in product((0, 1), repeat=2):
        x = np.floor(sx) + ix
        y = np.floor(sy) + iy
        weight = (1. - abs(sx - x)) * (1. - abs(sy - y))
        pos = (x + .5) * 1920 / src
        row = np.maximum(y, 0).astype(int)  # clamped top border
        if single:
            col = np.floor((pos - 96.) / 6.).astype(int)
            bits = line_bit(col)
            # HD15 low-height guard keeps the first physical row even when
            # its center falls at or below the logical two-pixel strip.
            written = (col >= 0) & (col < 288) & ((row == 0) | ((row + .5) * 1920 / src < 2.))
        else:
            col = np.floor((pos - 708.) / (3. if src >= 1280 else 4.2)).astype(int)
            bits = col + row * 120
            written = (col >= 0) & (col < 120) & (row < 2)
        # Index 240 is neutral background. The tile hint region isn't a data field.
        yield np.where(written & (bits < 240), bits, 240), weight


def captures():
    rows = frames.load()
    packets = Counter(wire.encode(row) for row in rows if row[236] == wire.GUIDING)
    bits = np.frombuffer(b"".join(packets), np.uint8).reshape(-1, 240)
    areas, valid = np.packbits(bits[:, 16:32], axis=1, bitorder="little").T
    enabled = np.ones_like(bits, dtype=bool)
    enabled[:, 48:] = (valid[:, None] & (1 << ((BITS[48:] - 48) // 24))) != 0
    count = np.array(list(packets.values()), dtype=int)
    silent = len(rows) - int(count.sum())
    assert all(wire.encode(r) == wire.EMPTY for r in rows if r[236] != wire.GUIDING)
    levels = Counter(r[239] for r in rows if r[236] == frames.VERSION + 2)
    return bits.T.copy(), enabled.T.copy(), areas, valid, count, silent, levels


def sample(bits, enabled, valid, single, src, dst, dx, dy):
    """Require every active field and sync threshold to survive. No CRC-only passes."""
    neighbors = list(lookup(src, dst, single, dx, dy))
    # Where the center bit alone dominates any opposite neighbors the sign
    # and header are provably good. Simulate every other probe explicitly.
    weight = sum((idx == BITS) * w for idx, w in neighbors)
    margin = np.where(BITS < 4, SYNC, 0.)
    probe = np.nonzero((2 * weight - 1 <= margin + 1e-12) & enabled.any(axis=1))[0]
    if not len(probe):
        return np.ones(len(valid), dtype=bool), weight.min()
    signal = np.zeros((len(probe), len(valid)))
    for idx, w in neighbors:
        used = (idx[probe] < 240) & (w[probe] > 0)
        fields = idx[probe[used]]
        if not len(fields):
            continue
        value = bits[fields].astype(float) * 2 - 1
        if single:
            value[fields >= 192] *= (valid & 0xc0) != 0
            value[(fields >= 120) & (fields < 192)] *= (valid & 0x38) != 0
        else:
            value[fields >= 120] *= (valid & 0xf8) != 0
        signal[used] += value * w[probe[used], None]
    signal[abs(signal) < 1e-12] = 0.
    ok = ((signal > 0) == bits[probe]) | ~enabled[probe]
    ok[probe < 2] &= abs(signal[probe < 2]) >= SYNC
    strict = (probe >= 2) & (probe < 4)
    ok[strict] &= abs(signal[strict]) > SYNC
    return ok.all(axis=0), weight.min()


def score(bits, enabled, areas, valid, weights, single, src, dst):
    total = np.bincount(areas, weights, minlength=137).astype(int)
    phases, minimum = [], 1.
    for dy, dx in product(PHASE, repeat=2):
        good, weight = sample(bits, enabled, valid, single, src, dst, dx, dy)
        minimum = min(minimum, weight)
        phases.append(np.bincount(areas, weights * good, minlength=137).astype(int))
    counts = np.array(phases)
    center = len(phases) // 2

    def group(ids):
        n = int(total[ids].sum())
        passing = counts[:, ids].sum(axis=1)
        return dict(frames=n, zero_phase_pass=int(passing[center]), phase_pass=int(passing.sum()),
                    phase_total=n * len(phases),
                    phase_pct=round(100 * float(passing.mean()) / n, 4) if n else None)

    return dict(all=group(slice(None)), act3_focus=group(list(FOCUS)),
                min_weight_of_intended_texels_240=round(float(minimum), 6),
                phase_pass_matrix_act3=counts[:, FOCUS].sum(axis=1).reshape(len(PHASE), -1).tolist(),
                focus_levels={str(lv): group([lv]) for lv in (4, *FOCUS)},
                static_failures_by_level={str(lv): int(missing) for lv, missing in
                                          enumerate(total - counts[center]) if missing},
                phase_failures_by_level={str(lv): int(missing) for lv, missing in
                                         enumerate(total * len(phases) - counts.sum(axis=0)) if missing})


def main():
    assert np.array_equal(line_bit(((centre(np.arange(288)) - 96.) // 6.).astype(int)), np.arange(288))
    bits, enabled, areas, valid, weights, silent, empty = captures()
    assert set(empty).isdisjoint(areas) and set(empty).union(areas) == set(range(1, 137))
    report = dict(
        kernel=frames.KERNEL, records=int(weights.sum())+silent, silent=silent,
        guided=int(weights.sum()), distinct_guided=len(weights), observed_levels=len(set(areas)),
        no_target_levels=sorted(empty), no_target_frames=sum(empty.values()),
        max_observed_slot_index=int(valid.max()).bit_length() - 1,
        focus_masks={str(lv): {hex(m): int(weights[(areas == lv) & (valid == m)].sum())
                               for m in sorted(set(valid[areas == lv]))} for lv in FOCUS},
        phase_source_texels=PHASE, phase_pairs=len(PHASE)**2,
        matrix_axes="Rows are dy, columns are dx in phase_source_texels order. Entries count passing frames.",
        scope="16:9 identity viewport. Equal input words and normalized color endpoints "
              "R/B=.55,.006. Bilinear interpolation, clamped top edge, neutral R=B=.278 background. "
              "Every active field and header must match. Phase is imposed, not measured. "
              "This model is not DLSS. It excludes T11 visibility, exposure, sharpening, "
              "history, motion vectors, occlusion, tile hints, map UI recognition and game FPS.",
        scenarios={})
    for src, dst in sorted({(w, w) for w in WIDTHS} | {(w, 1920) for w in WIDTHS if w <= 1920}):
        scenario = {}
        for mode in ("hd14_two_rows", "single_row_6px"):
            scenario[mode] = score(bits, enabled, areas, valid, weights, mode == "single_row_6px", src, dst)
        report["scenarios"][f"{src}_to_{dst}"] = scenario
        print(src, dst, *(f"{mode}={summary['all']['phase_pct']}%" for mode, summary in scenario.items()))
    report["totals"] = {mode: {metric: sum(ab[mode]["all"][metric] for ab in report["scenarios"].values())
                               for metric in ("phase_total", "phase_pass")} for mode in scenario}
    OUT.mkdir(exist_ok=True, parents=True)
    (OUT / "summary.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
