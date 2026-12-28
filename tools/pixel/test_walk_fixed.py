"""Structural tests for the compact walking atlas without game assets or a GPU."""
import json
import re
import unittest

from tools.pixel import walk_fixed as fixed


def table(name):
    source = fixed.OUT.read_text(encoding='utf-8')
    match = re.search(r'uint ' + name + r'\[(\d+)\]=\{([^}]+)\};', source)
    values = [int(v.strip(), 16) for v in match[2].replace('u', '').split(',') if v.strip()]
    assert len(values) == int(match[1])
    return values


RECIPES = table('walkFixedRecipe')
STARTS = table('walkFixedStart')
DATA = table('walkFixedData')


def unpack(area, variant):
    start = STARTS[(RECIPES[area] & 255) + variant]
    w, h, sx, sy = DATA[start].to_bytes(4, 'little')
    if area in (90, 91):
        graph = {}
        for i in range(w*h):
            mask = DATA[start+2+i//8] >> (4*(i % 8)) & 15
            for d, delta in enumerate((-1, 1, w, -w)):
                if not mask & (1 << d):
                    continue
                j = i + delta
                assert 0 <= j < w*h
                assert abs(i % w - j % w) + abs(i // w - j // w) == 1
                graph.setdefault(i, {})[j] = 5
        return w, h, sx, sy, graph
    cells = [(DATA[start + 1 + i//2] >> (16 * (i & 1))) & 65535 for i in range(w*h)]
    graph = {}
    for i, cell in enumerate(cells):
        # Recreate the shader's two incoming links from their sources.
        exits = ((cell & 255, 1, sy), (cell >> 8, w, sx),
                 ((cells[i-1] & 255) if i else 0, -1, sy),
                 ((cells[i-w] >> 8) if i >= w else 0, -w, sx))
        for crossing, delta, pitch in exits:
            if not crossing:
                continue
            other = i + delta
            assert 0 <= crossing-1 < pitch and 0 <= other < w*h
            assert abs(i % w - other % w) + abs(i//w - other//w) == 1
            graph.setdefault(i, {})[other] = crossing-1
    if w*h == 1:
        graph[0] = {}
    return w, h, sx, sy, graph


class WalkFixedTest(unittest.TestCase):
    def test_graphs_are_symmetric_connected_and_cover_targets(self):
        path = fixed.OUT.parents[4] / 'config' / 'targets.json'
        targets = json.loads(path.read_bytes())
        self.assertEqual(set(fixed.PITCH), {a for a, r in enumerate(RECIPES) if r})
        self.assertEqual(len(fixed.PITCH), 56)
        for a in fixed.PITCH:
            with self.subTest(area=a):
                count = RECIPES[a] >> 16
                self.assertEqual(count, fixed.ROLL.get(a, (0, fixed.SPECIAL.get(a, 1)))[1])
                for v in range(count):
                    w, h, sx, sy, graph = unpack(a, v)
                    self.assertLessEqual(w*h, 768)
                    queue = [min(graph)]
                    seen = set(queue)
                    for i in queue:
                        for j, opening in graph[i].items():
                            self.assertEqual(graph[j][i], opening)
                            if j not in seen:
                                queue.append(j)
                                seen.add(j)
                    self.assertEqual(seen, graph.keys())
                    for pin in targets[str(a)]:
                        if isinstance(pin, list):
                            _, x, y = pin
                            i = min(x//sx, w-1) + w*min(y//sy, h-1)
                            self.assertIn(i, graph, (v, pin))

    def test_causeway_stays_on_the_bridge(self):
        # The uninterrupted north-south strip in the Kurast Causeway
        # spans x=111..120. A wider side exit shares part of the same
        # middle band but leads to a temple, not to the opposite bank.
        w, h, sx, sy, graph = unpack(82, 0)
        column = 120 // sx
        self.assertGreater(h, 1)
        for row in range(h - 1):
            north = row * w + column
            south = north + w
            x = column * sx + graph[north][south]
            self.assertIn(x, range(111, 121))
            self.assertEqual(graph[south][north], graph[north][south])
        # The thin shoreline next to the bridge and the ledge by the
        # eastern temple are reachable only from the landing above.
        for x in (100, 150):
            east = (45 // sy) * w + x // sx
            self.assertNotIn(east, graph[east-1])
            self.assertNotIn(east-1, graph[east])

    def test_docks_cross_on_the_wooden_bridge(self):
        w, _, sx, sy, graph = unpack(75, 0)
        column = 132 // sx
        for y in (120, 140):
            south = (y // sy)*w + column
            north = south - w
            x = column*sx + graph[north][south]
            self.assertIn(x, range(130, 135))
            self.assertEqual(set(graph[north]), {north-w, south})

    def test_dock_landings_match_the_fixed_seams(self):
        # The room assignment and bend pairs in walkDockCell/walkDockDoor
        # depend on these three bidirectional boundaries in the fixed atlas.
        w, _, sx, sy, graph = unpack(75, 0)
        self.assertEqual((sx, sy), (20, 20))
        for x, y, dx, dy, crossing in ((7, 1, 0, 1, 145), (4, 4, 0, 1, 82),
                                        (3, 5, 1, 0, 112)):
            u = y*w + x
            v = u + dy*w + dx
            self.assertEqual(graph[u][v], graph[v][u])
            self.assertEqual((x*sx if dy else y*sy) + graph[u][v], crossing)
        west = 5*w + 3
        self.assertEqual(set(graph[west]), {west+1})

    def test_dungeon_approaches_end_on_the_connected_graph(self):
        for area in (90, 91):
            for variant in range(6):
                w, h, sx, sy, graph = unpack(area, variant)
                self.assertEqual((sx, sy), (10, 10))
                start = STARTS[(RECIPES[area] & 255) + variant]
                info = DATA[start+1]
                self.assertIn(((info >> 8) & 511) - 1, {-1, *graph})
                base = start + 2 + (w*h+7)//8
                end = base + (info & 255)
                previous = -1
                for row in DATA[base:end]:
                    cell = row & 511
                    self.assertLessEqual(previous, cell)
                    self.assertLess(cell, w*h)
                    previous = cell
                    x, y, u, v = (row >> n & 15 for n in (9, 13, 17, 21))
                    self.assertTrue(x <= u < sx and y <= v < sy)
                    code = row >> 25
                    if code < 25:
                        target = cell + code % 5 - 2 + w*(code // 5 - 2)
                    else:
                        turn = DATA[end+code-25]
                        target = turn & 511
                        self.assertLess(turn >> 9 & 255, 200)
                        self.assertLess(turn >> 17 & 255, 200)
                    self.assertIn(target, graph)

    def test_dungeon_grille_and_corner_contact(self):
        # Flayer Dungeon 3, file 5. The grille separates two walkable
        # centres. The next step towards the chest goes east, not west.
        w, _, _, _, graph = unpack(91, 5)
        start = 17*w + 8
        self.assertIn(start-1, graph)
        self.assertNotIn(start-1, graph[start])
        self.assertIn(start+1, graph[start])
        self.assertFalse(fixed.clear((0b11, 0b10), (0, 0), (1, 1)))
        self.assertTrue(fixed.clear((0b11, 0b11), (0, 0), (1, 1)))

    def test_sanctuary_pairs(self):
        w, h, sx, sy, graph = unpack(74, 0)
        self.assertEqual((w, h, sx, sy, len(graph)), (15, 15, 60, 60, 61))
        self.assertEqual(sum(len(row) for row in graph.values()), 136)
        self.assertEqual({t for row in graph.values() for t in row.values()}, {27})
        sectors, links = table('walkPadSector'), table('walkPadNext')
        for mask, pads in fixed.PADS.items():
            def island(x, y):
                return sectors[12*mask+y//5] >> (2*(x//5)) & 3
            jump = {}
            for x, y, u, v in pads:
                p, q = island(x, y), island(u, v)
                self.assertNotEqual(p, q)
                jump[x, y] = p, q
                jump[u, v] = q, p
            ids = {i for i, _ in jump.values()}
            for src in ids:
                for dst in ids - {src}:
                    current = src
                    for _ in range(2):
                        pad = links[3*mask+current] >> (16*(dst - int(dst > current))) & 65535
                        side, other = jump[pad & 63, pad >> 6]
                        self.assertEqual(side, current)
                        current = other
                        if current == dst:
                            break
                    self.assertEqual(current, dst)

    def test_layout_order_and_rle(self):
        self.assertEqual([fixed.selector(27, 0, [(119, x, 0)], ()) for x in (159, 154, 129)], [0, 1, 2])
        self.assertEqual([fixed.selector(1, 0, [(119, x, 0)], ()) for x in (84, 179, 114, 119)], [0, 1, 2, 3])
        self.assertEqual(fixed.bits([3, 2, 2], 9), 0b110011000)
        self.assertEqual(fixed.bits([3, 2, 2, 1], 9), 0b010011000)


if __name__ == '__main__':
    unittest.main()
