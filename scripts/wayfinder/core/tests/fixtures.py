"""Immutable game-input fixtures for the shared solver, independent of presentation."""
from contextlib import chdir
from dataclasses import dataclass
from functools import lru_cache
import json
from pathlib import Path
import shutil
import sys

SRC = Path(__file__).resolve().parent
WF = SRC.parents[1]
ART = WF.parents[1] / "artifacts"
HD = ART / "WayfinderHD13"
OUT = ART / "WayfinderCore/tests"
MAPS = ART / "PMWorld"
LIVE = 0x577F5095
STALE = 0x7877C735


def read(file):
    return json.loads(file.read_bytes())


@dataclass(frozen=True)
class Frame:
    group: str
    line: str
    seed: int | None
    level: int | None
    # Optional absolute exit coordinates measured independently of HD13.
    gates: tuple = ()
    bounds: tuple = ()


def move(x, y, *marks):
    """One frame, with continuity. Marks use original tag IDs and world subtiles."""
    fields = [-1, 1, x*2, y*2, x*2, y*2, 47.625]
    for code, u, v in marks:
        shift = 5 if code >= 310 else 0
        fields.extend((2*u+shift, 2*v+shift, code+.625))
    return " ".join(map(str, fields))+"\n"


def keep(line):
    return "-1 " + line.split(" ", 1)[1]


def padded(line, n):
    # Empty marker positions put the actual signals beyond one full group.
    fields = line.split()
    return " ".join(fields[:4] + ["0", "0", "47.125"]*n + fields[4:])+"\n"


def town_frames(seeds):
    """Use HD13's offline room simulator. Never run a historical release entry point."""
    sys.path.insert(0, str(HD))
    with chdir(HD):
        import town_compare as town
        from regress import offset
        from raw import frame
    mod = HD / "mods/WayfinderHD13/WayfinderHD13.mpq"
    work = OUT / "sim"
    work.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(HD / "sim.exe", work / "sim.exe")
    # The historic simulator stages tiles next to its executable. Redirect that
    # scratch space and resolve native files from the checked snapshot.
    town.D = work

    @lru_cache(None)
    def native_table(root, level):
        preset = root / ("data/hd/env/preset/"+town.names[level][0]+".json")
        result = {}
        for name in read(preset)["specialTiles"]:
            file = root / name.lower().replace("\\", "/")
            result[file.name] = town.rawgroups(file if file.is_file() else HD/"native"/file.name)
        return result

    town.table = native_table
    realized = town.simulate(mod, seeds + [STALE])
    for case in realized:
        g, lv = case[:2]
        line = town.line(mod, case)
        yield Frame("town-cold", line, g, lv)
        yield Frame("town-hit", keep(line), g, lv)
        yield Frame("town-shift", offset(line, 5, -5, hide=True), g, lv)
        if g in seeds[:2]:
            yield Frame("late-anchors", padded(line, 1031), g, lv)
            damage = offset(line, 0, 0, damage=True)
            yield Frame("bad-room", damage, None, None)
            yield Frame("room-retry", keep(line), g, lv)
            yield Frame("bad-warm", keep(damage), g, lv)
    # The HUD samples contain only 22 and 24 cells. Do not generate or complete
    # the missing cells from the expected seed.
    for lv in (103, 109):
        line = frame(lv)
        yield Frame("screenshot", line, LIVE, lv)
        yield Frame("screenshot-hit", keep(line), LIVE, lv)
        yield Frame("other-game", next(town.line(mod,c) for c in realized if c[:2] == (STALE,40)), STALE, 40)
        yield Frame("new-game", keep(line), LIVE, lv)
        yield Frame("waypoint", move(5632, 4372, (308, 5629, 4369)), LIVE, 106,
                    ((105, 5460, 4440), (107, 5617, 4382)))
        yield Frame("stairs", move(5618, 4381, (318, 5600, 4360)), LIVE, 106,
                    ((107, 5617, 4382),))
        yield Frame("exit-marker-lost", move(5460, 4439), LIVE, 106, ((105, 5460, 4440),))
        yield Frame("boundary", move(5460, 4440), LIVE, 105, ((106, 5460, 4440),))
        yield Frame("late-marker", move(5615, 4701, (322, 5600, 4680)), LIVE, 105,
                    ((106, 5640, 4700),))
        yield Frame("new-boundary", move(5644, 4701), LIVE, 106, ((105, 5640, 4700),))
        yield Frame("upper", move(4737, 2058, (307, 4734, 2054)), LIVE, 81)
        yield Frame("bazaar", move(4938, 2178, (307, 4934, 2174)), LIVE, 80)
        yield Frame("no-fix", move(46000, 46000), LIVE, None)
        yield Frame("return", move(4938, 2178, (307, 4934, 2174)), LIVE, 80)


def frames(quick):
    """Keep reset boundaries explicit so a failed town cannot inherit a seed."""
    camps = {r[0]: line for r, line in zip(read(ART/"PMNav4/ref.json"), read(HD/"town.json"), strict=True)}
    train = read(MAPS/"all.json")
    held = read(HD/"holdout.json")
    assert not (train.keys() & held.keys())
    use = list(train)[:1 if quick else 64] + list(held)[:1 if quick else 64]
    first = {str(g): m for g, difficulty, m in read(ART/"PMPure/gold.json") if difficulty == 2}
    yield Frame("no-signal", "1 1 0 0\n", None, None)
    yield Frame("no-seed", "1 1 10104 10104 10104 10104 47.625\n", None, None)
    yield from town_frames([int(k) for k in use[:2 if quick else 24]] + [0])
    for key in use:
        g = int(key)
        yield Frame("camp", camps[g], g, 1)
        yield Frame("camp-hit", keep(camps[g]), g, 1)
        if key == use[0]:
            yield Frame("late-anchors", padded(camps[g], 959), g, 1)
        split = "holdout" if key in held else "training"
        for i in range(1, 40):
            x, y, w, h, pins = first[key][str(i)]
            px, py = next(iter(pins.values()))
            line = move(x+min(w-1, max(1, px)), y+min(h-1, max(1, py)))
            yield Frame(split, line, g, i, bounds=(x, y, w, h))
        yield Frame("camp", camps[g], g, 1)
        world = (held if key in held else train)[key]
        for i in range(40, 137):
            x, y, w, h = world[str(i)][:4]
            tag = {40:301, 75:302, 103:303, 109:304}.get(i)
            u, v = x+min(100, w//2), y+min(100, h//2)
            line = move(u, v, *([(tag, u, v)] if tag else []))
            yield Frame(split, line, g, i, bounds=(x, y, w, h))
            if i in (59, 73, 76, 78, 80, 81, 92, 102, 106, 108, 110, 131, 136):
                yield Frame("walk", move(u+.375, v+.125), g, i)
    for key, stations in list(read(ART/"WayfinderW3/stations.json").items())[:1 if quick else 80]:
        g = int(key)
        for lv, act, obj, x, y, _ in stations:
            if lv not in (42,43,44,76,77,78,79,80,81,83,106,107,111,112,117):
                continue
            yield Frame("warp-origin", camps[g], g, 1)
            yield Frame("missing-light", move(x,y), g, lv)
            yield Frame("late-light", move(x+1,y+1,(304+act,x,y)), g, lv)
            yield Frame("depart", move(x+3,y+3), g, lv)

