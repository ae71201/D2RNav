"""Read room layouts and target offsets for tools.pixel.walk_channels.

The local input directory supplies ds1/{openings,palace}.json and
variant/catalog.json. The game consumes only the baked channel table.
"""

from dataclasses import dataclass
import json
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[2]
MAP = ROOT / 'scripts/wayfinder/core/map'


def read_json(path):
    return json.loads(path.read_bytes())


def pixel_bank(filename, function, version):
    """Read one Pixel lookup bank, excluding the alternative non-Pixel loader."""
    source = (MAP / filename).read_text(encoding='utf-8')
    bodies = re.findall(r'void\s+' + function + r'\(\)\s*\{([^}]*)\}', source)
    # loadRoomRows shares its closing brace with the non-Pixel branch.
    body = bodies[version].split('#else', 1)[0]
    words = {}
    for index, values in re.findall(r'lookup\[(\d+)\]\s*=\s*uint4\(([^)]+)\)', body):
        for offset, value in enumerate(values.split(',')):
            words[4 * int(index) + offset] = int(value.strip().removesuffix('u'), 0)
    return words


def sparse_index(bank, start, key):
    row = bank[start + key // 24]
    bit = 1 << (key % 24)
    if row & bit:
        return (row >> 24) + (row & (bit - 1)).bit_count()
    return None


def halfword(bank, start, index):
    return (bank[start + index // 2] >> (16 * (index % 2))) & 0xffff


def targets():
    """Mirror warpXY and pieceInfo. Target offsets live in the regular map banks."""
    waypoints = read_json(ROOT / 'config/maze_waypoints.json')
    first = pixel_bank('first.hlsli', 'loadWarps', 1)
    other = pixel_bank('banks.hlsli', 'loadRoomRows', 0)

    def lookup(preset, file):
        if str(preset) in waypoints:
            return tuple(waypoints[str(preset)])
        if preset <= 300:
            index = sparse_index(first, 672, 4 * preset + file)
            if index is None:
                return None
            xy = halfword(first, 723, index)
        else:
            index = sparse_index(other, 3952, preset)
            if index is None:
                return None
            desc = other[3998 + index]
            target = desc >> 24
            if not target:
                return None
            if target == 106:
                return (20, 50) if file else (40, 30)
            if target == 161:
                return (61, 55) if preset == 853 else (41, 55)
            slot = file % max(1, desc & 7)
            coord = (desc >> (3 + 7 * (slot & 3))) & 127
            xy = halfword(other, 4324, coord)
        return xy & 255, xy >> 8

    return lookup


def crossing(level, width, height):
    """Tangents for the two vertical edges followed by the horizontal edges."""
    if 34 <= level <= 36:
        return 20, 20
    if level in (47, 48, 49, 65):
        return 32, 22
    if 62 <= level <= 64:
        return 22, 22
    if level in (113, 115, 118):
        return 27, 27
    return height // 2, width // 2


def components(grid, width):
    """Yield four-connected floor components in stable row-major seed order."""
    seen = bytearray(len(grid))
    for start, floor in enumerate(grid):
        if not floor or seen[start]:
            continue
        seen[start] = 1
        queue = [start]
        for p in queue:
            for q in (p - 1, p + 1, p - width, p + width):
                if not 0 <= q < len(grid) or not grid[q] or seen[q]:
                    continue
                if abs(q - p) == 1 and q // width != p // width:
                    continue
                seen[q] = 1
                queue.append(q)
        yield queue


def find_landing(grid, width, height, target):
    """Move a blocked stair trigger to nearby main floor for reverse search only."""
    if target is None:
        return -1, -1
    x, y = target
    if 0 <= x < width and 0 <= y < height and grid[y * width + x]:
        return target
    main = max(components(grid, width), key=len, default=[])
    if not main:
        return -1, -1
    p = min(main, key=lambda q: ((q % width - x)**2 + (q // width - y)**2, q))
    return p % width, p // width


@dataclass
class Room:
    preset: int
    file: int
    width: int
    height: int
    tangent: tuple
    landing: tuple
    grid: bytes


def rooms_from(source):
    catalog = read_json(source / 'variant/catalog.json')
    openings = read_json(source / 'ds1/openings.json')
    palace = read_json(source / 'ds1/palace.json')
    goal = targets()
    ids = sorted({(d, f) for pairs in catalog.values() for d, f in pairs})
    levels = {d: int(level) for level, pairs in catalog.items() for d, _ in pairs}
    rooms = []
    for preset, file in ids:
        record = openings[f'{preset},{file}']
        width, height = record['w'], record['h']
        grid = bytes.fromhex(record['grid'])
        level = levels[preset]
        rooms.append(Room(preset, file, width, height,
                          crossing(level, width, height),
                          find_landing(grid, width, height, goal(preset, file)),
                          grid))

    # Four palace levels, each with four two-file slots. The last slot
    # addresses the second target of the level 52 southeast room.
    first_palace = len(rooms) + 1
    for slot in range(33):
        extra = slot == 32
        level = 52 if extra else 51 + slot // 8
        preset = (354 if level == 51 else 358) + (3 if extra else slot % 8 // 2)
        variants = [v for v in palace[str(level)] if v['def'] == preset]
        variant = variants[(slot % 2) % len(variants)]
        file = variant['file']
        record = openings[f'{preset},{file}']
        grid = bytes.fromhex(record['grid'])
        offsets = variant['tangent']
        tangent = max(offsets[:2]), max(offsets[2:])
        target = variant['goals'][int(extra)][1:] if variant['goals'] else None
        landing = find_landing(grid, 80, 80, target if target and target[0] >= 0 else None)
        rooms.append(Room(preset, file, 80, 80, tangent, landing, grid))
    return rooms, first_palace


def render(tables, first_palace, source):
    lines = [
        f'// Generated by tools/pixel/{source}',
        f'static const uint PORTAL_PALACE={first_palace}u;',
    ]
    for name, words in tables.items():
        lines.append(f'static const uint portal{name}Count={len(words)}u;')
        lines.append(f'static const uint portal{name}[{len(words)}]={{')
        for i in range(0, len(words), 10):
            lines.append(' ' + ','.join(f'0x{word:x}u' for word in words[i:i+10]) + ',')
        lines.append('};')
    return ('\n'.join(lines) + '\n').encode('ascii')
