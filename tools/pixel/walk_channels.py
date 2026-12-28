"""Bake the Map-only room atlas. No DS1, map seed or runtime asset is exported.

python -B -m tools.pixel.walk_channels --source artifacts/walk-portals --check
"""
import argparse
from collections import Counter, deque
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from .walk_portals import MAP, components, render, rooms_from

OUTPUT = MAP / 'walk_portal_data.hlsli'


def maximal(rows, width):
    """Enumerate maximal floor boxes, each with a bitset of its exact cells."""
    boxes = {}
    for y, mask in enumerate(rows):
        for bottom in range(y, len(rows)):
            mask &= rows[bottom]
            if not mask:
                break
            above = rows[y - 1] if y else 0
            below = rows[bottom + 1] if bottom + 1 < len(rows) else 0
            if above & mask == mask or below & mask == mask:
                continue
            rest = mask
            while rest:
                bit = rest & -rest
                end = (rest + bit) & ~rest
                run = end - bit
                rest -= run
                if above & run == run or below & run == run:
                    continue
                key = (bit.bit_length() - 1, y, end.bit_length() - 2, bottom)
                boxes[key] = sum(run << (j * width) for j in range(y, bottom + 1))
    return boxes


def indices(mask):
    while mask:
        bit = mask & -mask
        mask -= bit
        yield bit.bit_length() - 1


def cover(rows, w):
    candidates = maximal(rows, w)
    keep = {}
    floor = sum(m << (j*w) for j, m in enumerate(rows))
    for shift in (0, 1, w):
        need = floor & (floor >> shift)
        if shift == 1:
            need &= ~sum(1 << (w*j-1) for j in range(1, len(rows)+1))
        for r in keep.values():
            need &= ~(r & (r >> shift))
        while need:
            def score(key):
                bits = candidates[key]
                return (bits & (bits >> shift) & need).bit_count(), bits.bit_count()
            key = max(candidates, key=score)
            bits = keep[key] = candidates.pop(key)
            need &= ~(bits & (bits >> shift))
    return keep


def line(x, y, a, b, w):
    """Supercover. A diagonal corner must have two open neighbours."""
    dx, dy = abs(a-x), abs(b-y)
    sx, sy = (1 if a>x else -1), (1 if b>y else -1)
    tx, ty = dy, dx
    while (x,y) != (a,b):
        along = x != a and (y == b or tx <= ty)
        down = y != b and (x == a or ty <= tx)
        if along and down:
            yield x + sx + y*w
            yield x + (y+sy)*w
        if along:
            tx += 2*dy
            x += sx
        if down:
            ty += 2*dx
            y += sy
        yield x+y*w


def nearest(rectangles, x, y):
    best = 1<<30
    for left,top,right,bottom in rectangles:
        a = left if x<left else right if x>right else x
        b = top if y<top else bottom if y>bottom else y
        d = (a-x)**2 + (b-y)**2
        if d < best:
            best = d
            point = a,b
    return point


def ends(room):
    w,h = room.width,room.height
    side,cap = room.tangent
    if 705 <= room.preset <= 753:
        side = cap = 20
    openings = [(side,cap)]
    if 258 <= room.preset <= 298 or 354 <= room.preset <= 357 or 705 <= room.preset <= 753:
        openings.append((40,40))
    if 1003 <= room.preset <= 1058:
        openings.append((62,62))
    for t,u in openings:
        yield from ((0,t),(w-1,t),(u,h-1),(u,0))
    if room.landing[0] >= 0:
        yield room.landing


def terrain(room):
    w,h = room.width,room.height
    grid = bytearray(room.grid)
    for y in range(5):
        grid[y*w:y*w+5] = bytes(5)
    if not 258 <= room.preset <= 298:
        # Small free-standing columns do not separate corridors. Do not
        # simplify a pillar touching a wall, even at a diagonal corner.
        for block in components(bytes(1-c for c in grid), w):
            if len(block) > 25:
                continue
            xs,ys = [i%w for i in block],[i//w for i in block]
            if min(xs)<1 or max(xs)>=w-1 or min(ys)<1 or max(ys)>=h-1:
                continue
            if max(xs)-min(xs)>=5 or max(ys)-min(ys)>=5:
                continue
            if all(grid[v] or v in block for p in block for v in (p-w-1,p-w+1,p+w-1,p+w+1)):
                for p in block:
                    grid[p] = 1
    if room.preset == 290:
        grid[36*w+25:36*w+30] = bytes(5)
    portals = {x+y*w for x,y in ends(room) if 0<=x<w and 0<=y<h}
    islands = sorted(components(grid,w),key=len,reverse=True)
    rows = [0]*h
    for i,island in enumerate(islands):
        if i and portals.isdisjoint(island):
            continue
        for p in island:
            rows[p//w] |= 1 << (p%w)
    return rows,portals


def plan(room):
    """Keep shortest connections, then restore approaches hidden behind walls."""
    w = room.width
    rows,exits = terrain(room)
    raw = cover(rows,w)
    boxes,area = list(raw),list(raw.values())
    links = [sum(1<<i for i,b in enumerate(area) if a&b) for a in area]
    roots = [sum(1<<i for i,b in enumerate(area) if b>>p&1) for p in sorted(exits)]
    roots = [v for v in roots if v]
    full = (1<<len(area))-1
    floor = sum(m << (j*w) for j,m in enumerate(rows))

    def distances(active):
        result = []
        for root in roots:
            front = reached = root & active
            left = set(range(len(roots)))
            depth = 0
            while front and left:
                for i in sorted(left):
                    if roots[i]&front:
                        result.append((i,depth))
                        left.remove(i)
                spread = 0
                for i in indices(front):
                    spread |= links[i]
                front = spread & active & ~reached
                reached |= front
                depth += 1
            result.append(None)
        return result

    wanted = distances(full)
    use = full
    for i in sorted(indices(full),key=lambda i:area[i].bit_count()):
        if distances(use ^ (1<<i)) == wanted:
            use ^= 1<<i
    if not use:
        use = 1
    # The two largest layouts have many rooms. Reserve two mask rows
    # only for larger chambers. Allow a temporary overrun on irregular
    # river banks during authoring, then prune to the hard 64-box limit.
    cap = 256 if w == 120 else 64
    if 754<=room.preset<=795:
        cap = 22
    if 705<=room.preset<=753:
        cap = 28

    def approaches(active):
        rects = [boxes[i] for i in indices(active)]
        missing = floor
        for i in indices(active):
            missing &= ~area[i]
        for p in indices(missing):
            x, y = p % w, p // w
            a, b = nearest(rects, x, y)
            if any(not (rows[q // w] >> (q % w) & 1) for q in line(x, y, a, b, w)):
                yield p

    core = use.bit_count()
    while True:
        bad = sum(1 << p for p in approaches(use))
        if not bad or use.bit_count() >= cap:
            break
        old = use
        failed = bad
        while bad:
            j = max(range(len(area)),key=lambda i:((bad & area[i]).bit_count(),area[i].bit_count()))
            bad &= ~area[j]
            queue = deque([(j,1<<j)])
            visited = 1<<j
            while queue:
                k,path = queue.popleft()
                if 1<<k & use:
                    if (path|use).bit_count()<=cap:
                        use |= path
                    break
                for v in indices(links[k]&~visited):
                    visited |= 1<<v
                    queue.append((v,path|1<<v))
            # Recheck after a small batch. The new approaches can also
            # resolve nearby wall contacts without additional rectangles.
            if w == 120 and use.bit_count() >= old.bit_count() + 4:
                break
        if old == use:
            bad = failed
            break
    if use.bit_count() > 64:
        # The river bank can contain dozens of tiny stair-step notches.
        # Drop redundant approaches only if every off-route start stays safe.
        for i in sorted(indices(use),key=lambda i:area[i].bit_count()):
            trial = use ^ (1<<i)
            if distances(trial) != wanted:
                continue
            reached = 0
            for root in roots:
                reached |= root & trial
            front = reached
            while front:
                spread = 0
                for k in indices(front):
                    spread |= links[k]
                front = spread & trial & ~reached
                reached |= front
            if reached != trial:
                continue
            if next(approaches(trial), None) is None:
                use = trial
                if use.bit_count() <= 64:
                    break
    rects = [boxes[i] for i in indices(use)]
    if len(rects) > 64 or bad:
        raise ValueError(f'Unsafe or oversized room {room.preset}/{room.file}: {len(rects)}, {bad.bit_count()}')
    missing = floor
    for i in indices(use):
        missing &= ~area[i]
    return rects, core, missing.bit_count(), bad.bit_count(), floor.bit_count()


def _intervals(rects):
    for x, y, u, v in rects:
        if not (0 <= x <= u < 128 and 0 <= y <= v < 128):
            raise ValueError("Passage coordinate outside seven-bit range")
        yield x | (u << 7)
        yield y | (v << 7)


def _words(data):
    return [int.from_bytes(data[i:i+4], 'little') for i in range(0, len(data), 4)]


def pack(rooms, first_palace, plans):
    """Keep the exact ordered rectangles, including overlaps and duplicate rooms.

    Each axis is one dictionary byte (64..255), or two literal bytes
    (high six bits first). Grouping by room extent keeps common door spans
    together. A room loads sequentially on one lane, at most four bytes per box.
    """
    # Count each distinct shape once, since repeated variants share an offset.
    plans = list(plans)
    shapes = {}
    frequencies = [Counter() for _ in range(3)]
    for rects, *_ in plans:
        key = tuple(rects)
        if key in shapes:
            continue
        if not 1 <= len(key) <= 64:
            raise ValueError("Invalid number of passages")
        extent = max(map(max, key))
        group = 0 if extent < 60 else 1 if extent < 80 else 2
        shapes[key] = group
        frequencies[group].update(_intervals(key))

    codes, spans = [], bytearray()
    for counts in frequencies:
        common = [value for value, _ in counts.most_common(192)]
        codes.append({value: 64 + i for i, value in enumerate(common)})
        for value in common:
            spans.extend(value.to_bytes(2, 'little'))
        spans.extend(bytes(2 * (192 - len(common))))

    presets = [0] * (max(r.preset for r in rooms) + 1)
    # Template zero and byte offset zero both mean no room.
    index, stream, memo = bytearray(2), bytearray(1), {}
    for i, (room, (rects, *_)) in enumerate(zip(rooms, plans, strict=True), 1):
        if i < first_palace:
            if room.file == 0:
                presets[room.preset] = i
            assert presets[room.preset] + room.file == i
        key = tuple(rects)
        if key not in memo:
            memo[key] = len(stream)
            group = shapes[key]
            stream.append((group << 6) | (len(key) - 1))
            for value in _intervals(key):
                if value in codes[group]:
                    stream.append(codes[group][value])
                else:
                    stream.extend(value.to_bytes(2, 'big'))
            if len(stream) >= 65536:
                raise ValueError("Passage stream exceeds 16-bit byte offsets")
        index.extend(memo[key].to_bytes(2, 'little'))
    # One guard word so every read is a legal pair, including the last box.
    # The graph already addresses maze templates using ten bits. Palace
    # slots above 1023 have a separate index and never enter this table.
    if first_palace - 1 > 1023 or max(presets) > 1023:
        raise ValueError("The preset index exceeds the ten-bit room field")
    triples = [sum(v << (10 * j) for j, v in enumerate(presets[i:i+3]))
               for i in range(0, len(presets), 3)]
    return dict(Preset=triples, Room=_words(index), Span=_words(spans), Box=_words(stream)+[0])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,required=True)
    parser.add_argument('--output',type=Path,default=OUTPUT)
    parser.add_argument('--check',action='store_true')
    args = parser.parse_args()
    rooms, first_palace = rooms_from(args.source)
    with ProcessPoolExecutor(max_workers=6) as pool:
        plans = list(pool.map(plan,rooms,chunksize=3))
    tables = pack(rooms,first_palace,plans)
    size = sum(map(len,tables.values()))*4
    print('templates',len(rooms),'rectangles',sum(len(r[0]) for r in plans),'bytes',size,
          'open cells',sum(r[4] for r in plans),'unsafe approaches',sum(r[3] for r in plans))
    if size > 36 * 1024:
        raise SystemExit('Channel atlas exceeds the shader budget')
    content = render(tables, first_palace, "walk_channels.py. Map walking only.")
    if args.check:
        if args.output.read_bytes()!=content:
            raise SystemExit(f'Stale atlas: {args.output}')
    else:
        args.output.write_bytes(content)


if __name__=='__main__':
    main()
