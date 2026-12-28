"""Validate the jungle route graph without game data or GPU execution."""
from collections import deque
from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[2]
SOURCE = (ROOT / 'scripts/wayfinder/core/map/walk_outdoor.hlsli').read_text(encoding='utf-8')


def half_words(name):
    size, body = re.search(r'uint ' + name + r'\[(\d+)\]=\{([^}]+)\};', SOURCE).groups()
    words = [int(word, 16) for word in re.findall(r'0x([0-9a-f]+)u', body)]
    assert len(words) == int(size)
    return [value for word in words for value in (word & 65535, word >> 16)]


HEADER = half_words('forestRooms')
ROOMS = [word & 4095 for word in HEADER]
NODES = half_words('forestNodes')


def coord(node):
    if (node & 1023) in (33, 34):
        return (104, 79) if node & 1 else (6, 7)

    def decode(k):
        return 0 if not k else (159 if k == 31 else 5 * k + 2)
    return decode(node & 31), decode((node >> 5) & 31)


def vertices(kind):
    start = ROOMS[kind]
    return NODES[start:start + (NODES[start] >> 10)]


def approaches(kind):
    start = ROOMS[kind] + len(vertices(kind))
    for i in range(HEADER[kind] >> 12):
        lo, hi = NODES[start + 2 * i:start + 2 * i + 2]
        yield lo & 255, lo >> 8, hi & 7, (hi >> 3) & 31, (hi >> 8) & 63, hi >> 14


def entry(kind, x, y):
    points = list(map(coord, vertices(kind)))
    hidden = 0
    for left, top, width, height, index, hidden in approaches(kind):
        if left <= x <= left + width and top <= y <= top + height:
            return points[index]
    return min(points[:len(points) - hidden], key=lambda p: (x - p[0])**2 + (y - p[1])**2)


def links(kind):
    nodes = vertices(kind)
    graph = {coord(node): set() for node in nodes}
    for node in nodes[1:]:
        point = coord(node)
        parent = coord(nodes[node >> 10])
        graph[parent].add(point)
        graph[point].add(parent)
    return graph


def connected(graph, start, end):
    seen = {start}
    queue = deque([start])
    while queue:
        point = queue.popleft()
        for neighbor in graph[point] - seen:
            seen.add(neighbor)
            queue.append(neighbor)
    return end in seen


class WalkOutdoorTest(unittest.TestCase):
    def test_directory_and_parents(self):
        self.assertLessEqual(len(NODES), 4096)
        self.assertEqual(len(ROOMS), 174)
        self.assertFalse(ROOMS[0] or ROOMS[-1] or NODES[0])
        self.assertEqual(sum(bool(addr) for addr in ROOMS), 155)
        self.assertTrue(all(ROOMS[75:173]))  # Clearings and both end caps.
        cursor = 1
        for start in sorted(set(ROOMS) - {0}):
            self.assertEqual(cursor, start)
            kind = ROOMS.index(start)
            nodes = vertices(kind)
            self.assertTrue(0 < len(nodes) < 64)
            self.assertEqual(len(nodes), len(set(map(coord, nodes))))
            rules = list(approaches(kind))
            cursor += len(nodes) + 2 * len(rules)
            self.assertLessEqual(len(rules), 5)
            for left, top, width, height, index, hidden in rules:
                self.assertLess(left + width, 160)
                self.assertLess(top + height, 160)
                self.assertLess(index, len(nodes))
                self.assertEqual(hidden, rules[0][-1])
            for i, node in enumerate(nodes):
                x, y = coord(node)
                # The seam lookup scans at most eight slots.
                if x in (0, 159) or y in (0, 159):
                    self.assertLess(i, 8)
                    if x in (0, 159):
                        self.assertIn(y, (67, 97, 142))
                    else:
                        self.assertIn(x, (67, 97))
                # Every vertex must lead to a root without a cycle.
                seen = set()
                while i and nodes[i] >> 10 != i:
                    self.assertNotIn(i, seen)
                    seen.add(i)
                    i = nodes[i] >> 10
                    self.assertLess(i, len(nodes))
        self.assertIn(len(NODES) - cursor, (0, 1))

    def test_narrow_approaches(self):
        # Great Marsh. Two replayed seeds encountered the same blind
        # corner starting from (99,73) in different cells.
        self.assertEqual(entry(117, 99, 73), (107, 97))
        for y in range(40, 73):
            self.assertEqual(entry(52, 104, y), (104, 79))
        self.assertEqual(entry(171, 8, 8), (6, 7))
        # Reserved codes must not be treated as a mirrored seam.
        for kind, expected in ((52, 33), (171, 34)):
            codes = [value & 1023 for value in vertices(kind)]
            self.assertIn(expected, codes)
            self.assertNotIn(expected & 31, (0, 31))
            self.assertNotIn(expected >> 5, (0, 31))

    def test_neighboring_bridge(self):
        # Seed 42, Spider Forest. The two north exits of cell (1,1)
        # reach each other only by walking into (1,0) and back.
        south = links(52)
        self.assertFalse(connected(south, (67, 0), (97, 0)))
        north = links(72)
        self.assertTrue(connected(north, (67, 159), (97, 159)))
        self.assertTrue(connected(south, (0, 67), (67, 0)))
        self.assertFalse(connected(south, (0, 67), (97, 0)))

    def test_isolated_exit_bank(self):
        # Seed 42, Great Marsh. Starting alongside the west entrance
        # cannot give a straight line into the rest of this map.
        graph = links(58)
        self.assertFalse(connected(graph, (0, 67), (0, 97)))
        self.assertFalse(connected(graph, (0, 67), (67, 0)))
        self.assertTrue(connected(graph, (0, 97), (97, 0)))

    def test_dock_seam(self):
        west = links(165)
        east = links(167)
        self.assertFalse(connected(west, (159, 67), (159, 97)))
        self.assertTrue(connected(east, (0, 67), (0, 97)))
        for left, right in ((165, 167), (166, 168)):
            self.assertIn((159, 142), links(left))
            self.assertIn((0, 142), links(right))


if __name__ == '__main__':
    unittest.main()
