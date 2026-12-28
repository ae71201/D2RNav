"""Build the compact, undirected Map walking atlas from local d2-map output.

    python -B -m tools.pixel.walk_fixed --generator <d2-map.exe> --game <game> --check

The atlas stores shared boundary crossings, except in levels 90 and 91
where the iron grilles require a checked corridor graph. No collision
rasters, assets, or per-seed tables are exported. Training seeds are 0..79,
with 80..127 held out. Use the same 95039 reference as the navigation tests.
"""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import json
from pathlib import Path
import subprocess

OUT = Path(__file__).resolve().parents[2] / 'scripts/wayfinder/core/map/walk_fixed_data.hlsli'
# Subtiles per cell. Native room boundaries for ring mazes, the four arms
# of the Sanctuary, the three-room red portals and the siege strips. Split
# static single-room scenes into smaller blocks around their major passages.
# Anisotropic pitches follow corridor orientation. The long bridge (82)
# needs a separate band for its river crossing, while the temples (122/123)
# need intermediate crossings inside each 200-subtile room.
PITCH = {
    1: (30, 60), 13: 30, 14: 30, 15: 30, 16: 30, 17: 40, 20: 40, 25: (30, 32),
    26: 30, 27: (45, 28), 32: 25, 33: (25, 50), 37: 25, 38: (32, 45), 40: 40, 45: 30,
    46: 200, 50: (25, 45), 51: 80, 52: 80, 53: 80, 54: 80, 61: (20, 28), 74: 60,
    75: 20, 82: (25, 15), 83: (18, 35), 84: 80, 85: (45, 25),
    90: 10, 91: 10, 93: 25,
    94: 30, 95: 30, 96: (40, 35), 97: (35, 40), 98: 30, 99: 30,
    102: (15, 20), 103: 30, 109: 30, 110: 80, 114: (35, 60), 116: 40,
    119: 40, 120: 25, 121: 30, 122: (65, 150), 123: (150, 100), 124: 60, 125: 120,
    126: 120, 127: 120, 131: (28, 45), 134: 200, 135: 120,
}
# level -> (draws before file selection, number of distinct files).
# The special selectors below use the current act layout or a room stream.
ROLL = {25: (0, 2), 90: (0, 6), 91: (0, 6), 94: (0, 3),
        **{a: (0, 2) for a in range(95, 100)}, 114: (2, 4),
        116: (1, 6), 119: (1, 6), 124: (0, 4)}
SPECIAL = {1: 4, 27: 3, 40: 2, 45: 4, 125: 2, 126: 2, 127: 2, 135: 2}

# Teleport pads of the Sanctuary bridge rooms. Each pair has the same
# object kind within its own room. DS1 presets 509 + door mask, file 2.
# d2-map's public object list omits type 2, which carries several links.
PADS = {
    3: [(36, 27, 25, 27)],
    5: [(41, 27, 21, 22)],
    6: [(27, 26, 7, 11)],
    7: [(12, 36, 27, 11), (6, 7, 41, 57), (32, 31, 57, 41)],
    9: [(36, 27, 36, 37)],
    10: [(17, 31, 17, 20), (36, 37, 25, 37)],
    11: [(27, 30, 27, 36), (26, 42, 45, 57)],
    12: [(55, 32, 1, 37)],
    13: [(6, 7, 6, 47), (47, 21, 37, 36), (37, 26, 47, 46)],
    14: [(35, 17, 46, 22), (46, 32, 35, 42)],
}


def platforms(chunk):
    """Label disjoint 4-connected components within a 60-subtile room."""
    labels = {}
    count = 0
    for y, row in enumerate(chunk):
        while row:
            x = (row & -row).bit_length()-1
            row &= row-1
            if (x, y) in labels:
                continue
            q = [(x, y)]
            labels[x, y] = count
            for u, v in q:
                for a, b in ((u+1, v), (u-1, v), (u, v+1), (u, v-1)):
                    if a >= 0 and 0 <= b < len(chunk) and chunk[b] >> a & 1 and (a, b) not in labels:
                        q.append((a, b))
                        labels[a, b] = count
            count += 1
    return labels, count


def pad_table(grids):
    """Choose a source-side pad for every pair of distinct platforms."""
    signatures = {}
    for rows in grids:
        nodes, _ = graph(rows, 60, 60)
        for x, y in nodes:
            chunk = tuple(v >> (x*60) & ((1 << 60)-1) for v in rows[y*60:y*60+60])
            exits = {m: (i, j) for m, i, j in [(1, 0, 27), (2, 59, 27), (4, 27, 59), (8, 27, 0)]
                     if j < len(chunk) and chunk[j] >> i & 1}
            mask = sum(exits)
            if mask not in PADS or signatures.get(mask) == chunk:
                continue
            labels, _ = platforms(chunk)
            if len({labels[pos] for pos in exits.values()}) > 1:
                assert signatures.setdefault(mask, chunk) == chunk
    assert signatures.keys() == PADS.keys()
    sectors = [0] * (16*12)
    transfers = [0] * (16*3)
    for mask, chunk in signatures.items():
        labels, count = platforms(chunk)
        assert count in (2, 3)
        # The engine can report a pad on the first blocked subtile by its platform.
        def near(x, y):
            gap, i = min(((x-u)**2+(y-v)**2, i) for (u, v), i in labels.items())
            assert gap <= 1
            return i
        corners = {}
        for (x, y), i in labels.items():
            assert corners.setdefault((x//5, y//5), i) == i
        # Fill gaps by nearest platform. The generated table classifies
        # all positions and cannot be used as a collision mask.
        for y in range(12):
            for x in range(12):
                i = min(((x-u)**2+(y-v)**2, j) for (u, v), j in corners.items())[1]
                sectors[mask*12+y] |= i << (2*x)
        steps = {}
        for x, y, u, v in PADS[mask]:
            a, b = near(x, y), near(u, v)
            assert a != b
            steps[a, b] = x | y << 6
            steps[b, a] = u | v << 6
        for a in range(count):
            for b in range(count):
                if a == b:
                    continue
                # A missing direct link must go through the third platform.
                if (a, b) not in steps:
                    mid = 3-a-b
                    assert (a, mid) in steps and (mid, b) in steps
                    pad = steps[a, mid]
                else:
                    pad = steps[a, b]
                transfers[3*mask+a] |= pad << (16*(b - int(b > a)))
    return sectors, transfers


def draw(seed, count):
    lo, hi = seed, 666
    for _ in range(count):
        hi, lo = divmod(lo * 0x6ac690c5 + hi, 1 << 32)
    return lo


def selector(a, seed, exits, rows):
    """Variant ordering must agree with walkFixedChoice in walk_fixed.hlsli."""
    if a in (1, 27):
        x = next(x for id_, x, _ in exits if id_ == 119)
        return ((84, 179, 114, 119) if a == 1 else (159, 154, 129)).index(x)
    if a == 40:
        return int(not any(v & 1 for v in rows))
    if a == 45:
        if any(v & 1 for v in rows):
            return 0
        if rows[0]:
            return 2
        return 3 if len(rows) >= 160 and rows[159] else 1
    start = (draw(seed, 1) + a) & 0xffffffff
    if a in SPECIAL:
        # Same child stream as otherActs. Two vertical and two horizontal
        # chest variants share their respective pair of room boundaries.
        return (draw(draw(start, 1), 2) >> 1) & 1
    skip, files = ROLL.get(a, (0, 1))
    return draw(start, skip + 1) % files


def bits(intervals, width):
    """Expand one alternating skip/run list to a temporary bitset."""
    p = v = 0
    if len(intervals) % 2:  # A final skip has a run through the east boundary.
        intervals = [*intervals, width - sum(intervals)]
    for offset, length in zip(intervals[::2], intervals[1::2]):
        p += offset
        v |= ((1 << length) - 1) << p
        p += length
    return v


def graph(rows, px, py):
    # A crossing needs both abutting subtiles, not just two occupied rooms.
    w = (max(v.bit_length() for v in rows) + px - 1) // px
    occupied, edges = set(), {}
    for start in range(0, len(rows), py):
        j = start // py
        band = rows[start:start + py]
        merged = 0
        for v in band:
            merged |= v
        for i in range(w):
            if merged >> (px * i) & ((1 << px) - 1):
                occupied.add((i, j))
            if i:
                mask = sum(int((v >> (px*i - 1)) & 3 == 3) << n for n, v in enumerate(band))
                if mask:
                    edges[i-1, j, 0] = mask
            if j:
                mask = ((rows[start-1] & band[0]) >> (px*i)) & ((1 << px) - 1)
                if mask:
                    edges[i, j-1, 1] = mask
    return occupied, edges


def opening(mask, center):
    """Choose the middle of the widest opening, breaking ties near the centre."""
    spans = []
    while mask:
        start = (mask & -mask).bit_length() - 1
        length = ((mask >> start) ^ ((mask >> start) + 1)).bit_length() - 1
        mid = start + length // 2
        spans.append((length, -abs(mid-center), mid))
        mask &= ~(((1 << length) - 1) << start)
    return max(spans)[2]


def verify(nodes, doors, observed, key):
    if nodes != observed[0]:
        raise ValueError((key, 'different occupied cells', nodes ^ observed[0]))
    for edge, tangent in doors.items():
        if not (observed[1].get(edge, 0) >> tangent) & 1:
            raise ValueError((key, 'closed door', edge, tangent))


def plan(a, key, variants):
    px, py = (PITCH[a],) * 2 if isinstance(PITCH[a], int) else PITCH[a]
    samples = [graph(g, px, py) for g in variants]
    nodes = set.union(*(t[0] for t in samples))
    doors = {}
    for edge, first in samples[0][1].items():
        # At the southern bank of the Kurast Causeway a one-subtile
        # shoreline and a second, detached ledge touch adjacent cells.
        # Neither joins the north-south bridge. Turn on the landing above.
        if a == 82 and edge in ((3, 3, 0), (5, 3, 0)):
            continue
        allowed = first
        for sample in samples[1:]:
            allowed &= sample[1].get(edge, 0)
        if allowed:
            doors[edge] = opening(allowed, (px if edge[2] else py) // 2)
    for sample in samples:
        verify(nodes, doors, sample, key)
    w = max(x for x, y in nodes) + 1
    h = max(y for x, y in nodes) + 1
    if not (w <= 255 and h <= 255 and w*h <= 768):
        raise ValueError((key, w, h))
    queue = [min(nodes)]
    seen = set(queue)
    for x, y in queue:
        for dx, dy in ((1, 0), (0, 1), (-1, 0), (0, -1)):
            tx, ty = x+dx, y+dy
            if (tx, ty) not in seen and (min(x, tx), min(y, ty), abs(dy)) in doors:
                queue.append((tx, ty))
                seen.add((tx, ty))
    if nodes != seen:
        raise ValueError((key, 'disconnected', nodes - seen))
    payload = [0] * (w*h)
    for (x, y, axis), tangent in doors.items():
        payload[y*w + x] |= (tangent+1) << (axis*8)
    return nodes, doors, (w | h << 8 | px << 16 | py << 24, tuple(payload))


def clear(rows, a, b):
    """Test every touched subtile, including both neighbours of an exact corner."""
    x, y = a
    u, v = b
    if not rows[y] >> x & 1:
        return False
    dx, dy = abs(u-x), abs(v-y)
    sx, sy = (1 if u > x else -1), (1 if v > y else -1)
    tx, ty = dy, dx
    while (x, y) != b:
        if tx == ty and not (rows[y] >> (x+sx) & 1 and rows[y+sy] >> x & 1):
            return False
        along, down = tx <= ty, ty <= tx
        if along:
            x += sx
            tx += 2*dy
        if down:
            y += sy
            ty += 2*dx
        if not rows[y] >> x & 1:
            return False
    return True


def dungeon(area, rows):
    """Use the centre lines of the ten-subtile corridors, never a grille tile."""
    # Both presets use a 200-by-200 scene. The Flayer Dungeon variant
    # starts half a corridor farther in on each axis than the Swampy Pit.
    base = 5 if area == 91 else 0
    size = 19 if area == 91 else 20
    rows = rows + (0,) * (200-len(rows))
    if any(v >> (base+10*size) or v & ((1 << base)-1) or
           (v and not base <= y < base+10*size) for y, v in enumerate(rows)):
        raise ValueError('Dungeon extends outside the routing grid')

    def origin(i):
        return base+10*(i % size), base+10*(i // size)

    def adjacent(i):
        for d, j in enumerate((i-1, i+1, i+size, i-size)):
            if j in points and abs(j % size - i % size) <= 1:
                yield d, j

    def connect():
        links = {i: sum(1 << d for d, j in adjacent(i) if clear(rows, p, points[j]))
                 for i, p in points.items()}
        todo = [min(points)]
        seen = set(todo)
        for i in todo:
            for d, j in adjacent(i):
                if links[i] & (1 << d) and j not in seen:
                    seen.add(j)
                    todo.append(j)
        return links, seen

    points = {}
    for i in range(size*size):
        x, y = origin(i)
        if rows[y+5] >> (x+5) & 1:
            points[i] = x+5, y+5
    links, seen = connect()
    adjustment = 0
    if len(seen) != len(points):
        # Two layouts have a bend exactly at a blocked centre. Search the
        # corresponding tile for a visible connection between components.
        choices = []
        for i in range(size*size):
            near = {j for _, j in adjacent(i)}
            if i in points or not near & seen or not near - seen:
                continue
            x, y = origin(i)
            for a, b in product(range(10), repeat=2):
                p = x+a, y+b
                visible = {j for j in near if clear(rows, p, points[j])}
                if visible & seen and visible - seen:
                    choices.append(((a-5)**2+(b-5)**2, i, a, b, p))
        if not choices:
            raise ValueError('No visible bend connects the dungeon corridors')
        _, i, a, b, bend = min(choices)
        points[i] = bend
        adjustment = ((i+1) << 8) | (a << 17) | (b << 21)
        links, seen = connect()
    if len(seen) != len(points):
        raise ValueError('Unconnected dungeon corridors')

    # Only exceptional subtiles need a rule. The same lookup handles
    # approaches from the player and departures to a physical target.
    rules, turns = [], []
    for i in range(size*size):
        x, y = origin(i)
        tile = {(u, v) for u in range(x, x+10) for v in range(y, y+10) if rows[v] >> u & 1}
        left = {p for p in tile if i not in points or not clear(rows, p, points[i])}
        if not left:
            continue
        near = [j for j in points if abs(i % size - j % size) <= 2 and abs(i // size - j // size) <= 2]
        while left:
            start = min(left)
            candidates = []
            for j in near:
                if not clear(rows, start, points[j]):
                    continue
                visible = {p for p in left if clear(rows, p, points[j])}
                for end in visible:
                    a, b = start
                    c, d = end
                    b, d = min(b, d), max(b, d)
                    part = {p for p in tile if a <= p[0] <= c and b <= p[1] <= d}
                    if all(clear(rows, p, points[j]) for p in part):
                        candidates.append((-len(part & left), -len(part), j, a, b, c, d))
            if candidates:
                _, _, j, a, b, c, d = min(candidates)
                left -= {p for p in left if a <= p[0] <= c and b <= p[1] <= d}
                code = j % size - i % size + 2 + 5*(j // size - i // size + 2)
            else:
                # Rare inside corners require a short first leg before joining.
                _, j, (u, v) = min(
                    (sum((s-t)**2 for s, t in zip(start, p)) +
                     sum((s-t)**2 for s, t in zip(p, points[j])), j, p)
                    for j in near for p in tile if clear(rows, start, p) and clear(rows, p, points[j]))
                a, b = c, d = start
                left.remove(start)
                code = 25 + len(turns)
                turns.append(j | (u << 9) | (v << 17))
            if code >= 128 or len(rules) >= 255:
                raise ValueError('Too many dungeon approaches')
            # Cell id, four inclusive bounds within the tile, then a
            # 5-by-5 relative cell index or the index of a two-leg approach.
            rules.append(i | ((a-x) << 9) | ((b-y) << 13) |
                         ((c-x) << 17) | ((d-y) << 21) | (code << 25))
    shape = size | (size << 8) | (10 << 16) | (10 << 24)
    masks = [sum(links.get(i+j, 0) << (4*j) for j in range(8))
             for i in range(0, size*size, 8)]
    return (shape, adjustment | len(rules), *masks, *rules, *turns)


def emit(name, values):
    lines = [f'static const uint {name}[{len(values)}]={{']
    for i in range(0, len(values), 8):
        lines.append(' ' + ','.join(f'0x{x:08x}u' for x in values[i:i+8]) + ',')
    lines.append('};')
    return lines


def atlas(training, holdout):
    groups = defaultdict(set)
    for seed, levels in training:
        if levels.keys() != PITCH.keys():
            raise ValueError((seed, levels.keys() ^ PITCH.keys()))
        for a, (width, grid, pins) in levels.items():
            rows = tuple(bits(row, width) for row in grid)
            groups[a, selector(a, seed, pins, rows)].add(rows)
    templates, payload, plans, entries = {}, [], {}, [0]
    codes = [0] * 137
    for a in sorted(PITCH):
        skip, count = ROLL.get(a, (0, SPECIAL.get(a, 1)))
        codes[a] = len(entries) | (skip << 8) | (count << 16)
        for k in range(count):
            key = (a, k)
            if not groups[key]:
                raise ValueError((key, 'missing layout'))
            if a in (90, 91):
                if len(groups[key]) != 1:
                    raise ValueError((key, 'dungeon layout is not deterministic'))
                entries.append(len(payload))
                payload.extend(dungeon(a, next(iter(groups[key]))))
                continue
            nodes, doors, template = plan(a, key, sorted(groups[key]))
            plans[key] = (nodes, doors)
            if template not in templates:
                templates[template] = len(payload)
                shape, data = template
                payload.append(shape)
                payload.extend(data[i] | ((data[i+1] if i+1 < len(data) else 0) << 16)
                               for i in range(0, len(data), 2))
            entries.append(templates[template])
    if len(entries) > 255:
        raise ValueError('Too many fixed variants')
    total = 0
    for seed, levels in holdout:
        if levels.keys() != PITCH.keys():
            raise ValueError((seed, 'missing levels'))
        for a, (width, grid, pins) in levels.items():
            rows = tuple(bits(row, width) for row in grid)
            key = (a, selector(a, seed, pins, rows))
            if a in (90, 91):
                if rows not in groups[key]:
                    raise ValueError((seed, key, 'unexpected dungeon layout'))
                continue
            nodes, doors = plans[key]
            pitch = PITCH[a]
            verify(nodes, doors, graph(rows, *((pitch, pitch) if isinstance(pitch, int) else pitch)), (seed, key))
            total += len(doors)
    sectors, transfers = pad_table(groups[74, 0])
    dungeon_count = sum(ROLL[a][1] for a in (90, 91))
    print(f'{len(PITCH)} levels, {len(plans)+dungeon_count} layouts, {len(templates)+dungeon_count} unique graphs, '
          f'{total} holdout door checks, {4*(len(payload)+len(codes)+len(entries)+len(sectors)+len(transfers))} bytes')
    lines = ['// Generated by tools/pixel/walk_fixed.py. Two forward crossings per cell,',
             '// encoded as tangent + 1, zero means no door. The reverse end reads its neighbour.']
    for name, values in [('walkFixedRecipe', codes), ('walkFixedStart', entries), ('walkFixedData', payload),
                         ('walkPadSector', sectors), ('walkPadNext', transfers)]:
        lines.extend(emit(name, values))
    return '\n'.join(lines) + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--generator', type=Path, required=True)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()

    def collect(seed):
        levels = {}
        for act in range(5):
            blob = subprocess.check_output([args.generator, args.game, '--seed', str(seed),
                                            '--difficulty', '2', '--act', str(act)], timeout=60)
            for line in blob.splitlines():
                if not line.startswith(b'{'):
                    continue
                rec = json.loads(line)
                for level in rec.get('levels', [rec]):
                    a = level.get('id')
                    if a in PITCH:
                        pins = [(o['id'], o['x'], o['y']) for o in level['objects']
                                if o.get('type') == 'exit' or o.get('name') == 'Waypoint']
                        levels[a] = level['size']['width'], level['map'], pins
        return seed, levels

    with ThreadPoolExecutor(2) as pool:
        source = atlas(pool.map(collect, range(80)), pool.map(collect, range(80, 128)))
    if args.check:
        if OUT.read_text(encoding='utf-8') != source:
            raise ValueError(f'Stale atlas: {OUT}')
    else:
        OUT.write_text(source, encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
