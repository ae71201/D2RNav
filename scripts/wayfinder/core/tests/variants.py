"""Additional cooperative solver coverage independent of the regular replay."""

from contextlib import chdir
from itertools import product
from random import Random
import sys

from fixtures import ART, HD, Frame, keep, padded, read


def scheduled_tiles(raw, lv, seed, sequence, delta=0):
    """Generate an observation from two independent room streams, without the solver."""
    def stream(lo):
        state = (666 << 32) | (lo & 0xffffffff)
        while True:
            state = (state & 0xffffffff) * 0x6ac690c5 + (state >> 32)
            yield state & 0xffffffff

    face = 6 if lv == 103 else 7
    n = 16 if lv == 103 else 10
    root = stream(next(stream(seed)) + lv)
    steps = [next(root) for _ in range(12)]
    tiles = {}
    for k, (points, ticks) in enumerate(zip(raw.terms(lv), sequence, strict=True)):
        spawn = raw.meta[7*face + 5 + k] + delta
        room = stream(next(stream(steps[spawn-1])))
        draws = [next(room) for _ in range(max(ticks))]
        for cell, tick in zip(points[0], ticks, strict=True):
            tiles[raw.xy(cell)] = n - 1 - draws[tick-1] % n
    return tiles


def markers(lv, tiles, *, anchor="both", offset=(0, 0)):
    x, y = (10095, 10085) if lv == 103 else (10195, 10045)
    fields = [1, 1, x, y, x+1, y+1, 47.625]
    if anchor in ("both", "spawn"):
        fields.extend([x+1, y+1, 227.625 if lv == 103 else 228.625])
    if anchor in ("both", "fixed"):
        fields.extend([x, y if lv == 103 else y+10, 175.625 if lv == 103 else 176.625])
    if anchor == "station":
        fields.extend([x+20, y, 308.625 if lv == 103 else 309.625])
    for (i, j), code in tiles.items():
        fields.extend([x + 10*i + offset[0], y + 10*j + offset[1], 128.625 + code])
    return " ".join(map(str, fields))+"\n"


def variants():
    sys.path.insert(0, str(HD))
    with chdir(HD):
        import raw
        from town13 import extra
    records = read(ART / "PMNav4/ref.json")
    camps = read(HD / "town.json")
    for (seed, *_), line in zip(records, camps, strict=True):
        fields = line.split()
        if fields[6] != '48.625':
            raise ValueError("Missing Act I anchor")
        unanchored = " ".join(fields[:4]+fields[7:])+"\n"
        yield Frame("camp-no-anchor", unanchored, seed, 1)
        yield Frame("camp-anchor-arrives", keep(line), seed, 1)
    rng = Random(95039)
    for lv, face in ((103, 6), (109, 7)):
        schedules = []
        for models, additions in zip(raw.terms(lv), extra[face], strict=True):
            schedules.append([tuple((tag >> 10) & 255 for tag in row) for row in models] + additions)
        for j, pair in enumerate(product(*schedules)):
            g = rng.getrandbits(32)
            tiles = scheduled_tiles(raw, lv, g, pair)
            yield Frame("timing", markers(lv, tiles), g, lv)
            reverse = {key: (15 if lv == 103 else 9)-v for key, v in tiles.items()}
            yield Frame("reversed", markers(lv, reverse), g, lv)
            shift = (-2, -1, 1, 2)[j % 4]
            shifted = scheduled_tiles(raw, lv, g, pair, shift)
            yield Frame("shifted-ticks", markers(lv, shifted), g, lv)
            if j % 5 == 0:
                for missing in (1, 2):
                    sparse = dict(tiles)
                    for pos in list(tiles)[5:5+missing]:
                        del sparse[pos]
                    yield Frame(f"missing-{missing}", markers(lv, sparse), g, lv)
                few = dict(list(tiles.items())[:7])
                yield Frame("too-few", markers(lv, few), None, None)
                yield Frame("filled", keep(markers(lv, tiles)), g, lv)
        for anchor in ("fixed", "spawn", "station"):
            for n in (126, 127, 128, 129, 255, 256, 511, 512, 959, 1023, 1024, 1535, 1919):
                line = markers(lv, tiles, anchor=anchor)
                yield Frame("stride-"+anchor, padded(line, n), g, lv)
        for dx, dy in product((-5, 5), repeat=2):
            line = markers(lv, tiles, anchor="spawn", offset=(dx, dy))
            yield Frame("ambiguous-grid", line, g, lv)
