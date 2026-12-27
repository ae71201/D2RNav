"""Assign BIN-only LDS storage after the navigation includes have expanded.

The map publisher runs on lane zero. Acquisition constants have several
writers and are visible to all lanes after the existing acquisition fence.
Neither region aliases the nav/monster scratch arena.
"""
import re


def _replace_once(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f"Unexpected BIN shader layout near {old!r}")
    return source.replace(old, new)


# The declared field order determines the order of the zero initialization.
# Some map variants already keep pins in cells[], so they need no new slots.
_ROUTE_FIELDS = """
    pins extraPins approximate waypoint waypointEstimate savedWest savedEast
    savedSand forestKey savedIce gateHint riverHint desertA desertB otherTowerStair
    landingFrom leftOtherStair allowedRules stationPos stationAct fixKind landmark
    cfgA cfgB board court moorBridge sandRow sandTail iceRow kurastSide adaptiveInfo
    kurastBase riverPin templeLevel temples
""".split()

# Values local to locateAndPublish that cross the long route expansion.
_DEPARTURE = {
    "uint": "prior lv o z prev motion flags last portal candidates evidence act g",
    "int2": "travel",
    "bool": "validLast townGap localStep station witnessed needExit",
    "float2": "hero",
}


def route_state(source):
    """Use the original static zero-initialization semantics on the sole owner."""
    fields = set(_ROUTE_FIELDS)
    if "static const uint PIN_BASE=" in source:
        fields.difference_update(("pins", "extraPins"))
    moved = []

    def declare(match):
        kind, names = match.groups()
        names = names.split(",")
        shared = [name for name in names if name in fields]
        if not shared:
            return match[0]
        moved.extend(shared)
        private = [name for name in names if name not in fields]
        prefix = f"static {kind} {','.join(private)};\n" if private else ""
        return prefix + f"groupshared {kind} {','.join(shared)};"

    publish = "void locateAndPublish(){"
    begin = source.index("static uint stepOnce;")
    end = source.index(publish)
    region = re.sub(r"^static ((?:u?int|bool)[24]?) ([\w,]+);", declare, source[begin:end], flags=re.M)
    source = source[:begin] + region + source[end:]
    if len(moved) != len(fields) or set(moved) != fields:
        raise ValueError("Changed map state declarations")
    entry = "  stepOnce=mapStep;\n  locateAndPublish();"
    guard = source.rindex("[branch]if(lane==0){", 0, source.index(entry))
    if source.count("locateAndPublish();") != 1 or "\n }" in source[guard:source.index(entry)]:
        raise ValueError("Map state must remain private to lane zero")
    init = "  // Lane 0 alone touches these fields in the map solver.\n"
    init += "".join(f"  {name}=0;\n" for name in moved)
    source = _replace_once(source, entry, init + entry)

    # Save only on a miss. Resolve cannot reference its caller's local values.
    decl, save, restore = [], [], []
    for kind, names in _DEPARTURE.items():
        fields = names.split()
        decl.append(f"groupshared {kind} " + ",".join("hold_" + f for f in fields) + ";")
        save.extend(f"   hold_{f}={f};" for f in fields)
        restore.extend(f"   {f}=hold_{f};" for f in fields)
    source = _replace_once(source, publish, "\n".join(decl + [publish]))
    call = "   if(area)resolveArea(act);"
    note = "   // Retain the departure while finding a new route."
    return _replace_once(source, call, "\n".join([note, *save, call, *restore]))


def _town_table(source, name, count):
    pattern = rf"static const uint {name}\[{count}\]=\{{(\d+u(?:,\d+u)*)\}};"
    match = re.search(pattern, source)
    if not match or len(values := re.findall(r"(\d+)u", match[1])) != count:
        raise ValueError(f"Unexpected {name} layout")
    return match[0], list(map(int, values))


def _pack_camps(source):
    # Three (x,y) pairs per word. Keep the canonical row-major indices in
    # the generated file shared with the other solvers.
    table, positions = _town_table(source, "campPositions", 90)
    indices, offsets = _town_table(source, "campOffsets", 5)
    if (offsets[0] != 0 or offsets[-1] != len(positions)
            or offsets != sorted(offsets) or max(positions) >= 31 * 31):
        raise ValueError("Camp coordinates or ranges out of bounds")
    pairs = [(n % 31) | ((n // 31) << 5) for n in positions]
    packed = [x | (y << 10) | (z << 20) for x, y, z in zip(*[iter(pairs)] * 3, strict=True)]
    values = ",".join(f"{v}u" for v in packed)
    source = _replace_once(source, table, f"static const uint packedCamp[{len(packed)}]={{{values}}};")
    source = _replace_once(source, indices, "")
    start = int.from_bytes(bytes(offsets[:-1]), "little")
    stop = int.from_bytes(bytes(offsets[1:]), "little")
    source = _replace_once(
        source, "LOOP for(uint j=campOffsets[f];j<campOffsets[f+1];j++){",
        f"uint start=(0x{start:08x}u>>(f*8))&255u,stop=(0x{stop:08x}u>>(f*8))&255u;\n"
        "    LOOP for(uint j=start;j<stop;j++){")
    source = _replace_once(source, "uint pos=campPositions[j];",
                           "uint pos=(packedCamp[j/3u]>>(10u*(j%3u)))&1023u;")
    return _replace_once(source, "uint2(pos%31,pos/31)", "uint2(pos&31u,pos>>5u)")


def _group_writers(source):
    # Assign three consecutive chunks to each writer. All stores still
    # precede the original group barrier. Reject new lane-dependent logic.
    for name in ("loadGuardQR", "loadKurastRetry", "loadCampRetry"):
        begin = source.index(f"void {name}(")
        end = source.index("\n}", begin) + 2
        loader = source[begin:end]
        pattern = r"if\(lane==(\d+)\)"
        guards = re.findall(pattern, loader)
        if not guards or loader.count("lane") != len(guards) + 1:
            raise ValueError(f"Unexpected writer predicate in {name}")
        grouped = re.sub(pattern, lambda m: f"if(lane=={int(m[1]) // 3})", loader)
        source = _replace_once(source, loader, grouped)
    return source


def transform(nav: str) -> str:
    return _group_writers(_pack_camps(route_state(nav)))
