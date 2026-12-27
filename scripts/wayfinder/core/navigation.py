"""Compile the editable target lists for the native shader passes."""
from pathlib import Path

if __package__:
    from .captions import CONFIG, WAYPOINT, LABELS, RESERVED, labels, read_table
else:
    from captions import CONFIG, WAYPOINT, LABELS, RESERVED, labels, read_table


def point(values, key):
    if not isinstance(values, list) or len(values) != 2 or any(
            type(v) is not int or not 0 <= v <= 2048 for v in values):
        raise ValueError(f"Invalid local coordinates at {key}: {values}")
    return f"int2({values[0]},{values[1]})"


def display_order(row, selected, area):
    """Keep omitted doors available to the scene validator, even with no HUD."""
    if not isinstance(selected, list) or any(type(v) is not int or not v for v in selected):
        raise ValueError(f"Area {area}: expected a list of visible IDs")
    remaining = list(row)
    ordered = []
    for target in selected:
        for i, item in enumerate(remaining):
            if (item[0] if isinstance(item, list) else item) == target:
                ordered.append(remaining.pop(i))
                break
        else:
            raise ValueError(f"Area {area}: no remaining destination with ID {target}")
    return ordered + remaining, (1 << len(row)) - (1 << len(selected))


def targets(config=CONFIG, selection=None, *, pixel_map=False):
    rows = read_table(config / "targets.json")
    if rows.keys() != set(range(1, 137)):
        raise ValueError("Expected exactly one target list per area 1..136")
    names = labels(config=config)
    orders = [bytes(8)]
    anchors = []
    columns = [[] for _ in range(9)]
    visible = read_table(Path(selection)) if selection is not None else {}
    if not visible.keys() <= rows.keys():
        raise ValueError("Display overrides must use area IDs 1..136")
    hidden = []
    for area in range(1, 137):
        row = rows[area]
        if not isinstance(row, list) or len(row) > 8:
            raise ValueError(f"Area {area}: expected at most eight targets")
        ids, fixed = [], []
        if area in visible:
            row, mask = display_order(row, visible[area], area)
            if mask:
                hidden.append(f" if(level=={area})return {mask}u;")
        for slot, item in enumerate(row):
            target = item
            if isinstance(item, list) and item:
                target = item[0]
                pos = point(item[1:], area)
                if pixel_map:
                    # Route slots are assigned after applying the user's order.
                    # Like the shader, reserve zero for "no fixed point".
                    code = 1 + item[1] + (item[2] << 16)
                    columns[8 if target == WAYPOINT else slot].append((area, code))
                elif target == WAYPOINT:
                    fixed.append(f"markWaypoint({pos});")
                else:
                    bank = "pins" if slot < 4 else "extraPins"
                    destination = (f"cells[PIN_BASE+{slot}]" if pixel_map
                                   else f"{bank}[{slot % 4}]")
                    fixed.append(f"if(all({pos}<=span)){destination}=pack({pos})+1;")
            if (type(target) is not int or not 0 <= target < LABELS
                    or (target and not names[target]) or (not target and isinstance(item, list))):
                raise ValueError(f"Area {area}: missing or invalid target ID {target!r}")
            ids.append(target)
        if ids.count(WAYPOINT) > 1:
            raise ValueError(f"Area {area}: duplicate waypoint")
        orders.append(bytes(ids).ljust(8, b"\0"))
        if fixed:
            anchors.append(f" if(area=={area}){{{''.join(fixed)}return;}}")

    if pixel_map:
        # Emit the sparse columns as immediate operands. One range check per
        # occupied slot covers all areas, including duplicate destinations.
        for slot, column in enumerate(columns):
            if not column:
                continue
            expr = "0u"
            if len(column) > 48:
                # Split long lists to keep the parser depth bounded even when
                # every area defines all eight custom slots.
                anchors.append(f" uint prior{slot}=0u;")
            for index, (area, code) in enumerate(reversed(column)):
                if index and index % 48 == 0:
                    anchors.append(f" prior{slot}={expr};")
                    expr = f"prior{slot}"
                expr = f"select(area=={area}u,{code}u,{expr})"
            anchors.append(f" uint fixed{slot}={expr};")
            if slot == 8:
                anchors.append(" if(fixed8)markWaypoint(unpack(fixed8-1u));")
            else:
                anchors.append(f" cells[PIN_BASE+{slot}]=select(all(unpack(fixed{slot}-1u)<=span),fixed{slot},0u);")

    def word(row):
        return f"0x{int.from_bytes(row, 'little'):08x}u"

    # Keep route IDs as immediate operands on Radeon, including custom orders.
    def route_tree(rows, start=0, depth=0):
        if all(row == rows[0] for row in rows):
            return word(rows[0])
        mid = len(rows) // 2
        left = route_tree(rows[:mid], start, depth + 1)
        right = route_tree(rows[mid:], start + mid, depth + 1)
        # Keep the top of the immediate tree conditional. The small leaf
        # groups can use scalar selects without introducing an indexed array.
        if pixel_map and depth >= 3:
            return f"select(id<{start + mid}u,{left},{right})"
        return f"(id<{start + mid}u?{left}:{right})"

    lines = [f"static const uint WAYPOINT_ID={WAYPOINT};",
             "uint routeIds(uint id){", f" return {route_tree([row[:4] for row in orders])};", "}",
             "uint tailIds(uint id){"]
    for area, row in enumerate(orders):
        if any(row[4:]):
            lines.append(f" if(id=={area})return {word(row[4:])};")
    lines += [" return 0;", "}", "uint hiddenTargets(uint level){", *hidden,
              " return 0;", "}", "void fixedTargets(){", *anchors, "}"]
    for kind in ("maze", "jungle"):
        offsets = read_table(config / f"{kind}_waypoints.json")
        lines.append(f"int2 {kind}WaypointOffset(uint def){{")
        packed = "0u"
        compact = pixel_map and len(offsets) <= 48
        for key, coords in offsets.items():
            if not 0 < key <= 65535:
                raise ValueError(f"Invalid {kind} room ID {key}")
            position = point(coords, key)
            if compact:
                code = 1 + coords[0] + (coords[1] << 16)
                packed = f"select(def=={key}u,{code}u,{packed})"
            else:
                lines.append(f" if(def=={key})return {position};")
        if compact:
            lines += [f" uint pos={packed};", " return select(pos!=0u,unpack(pos-1u),int2(-1,-1));", "}"]
        else:
            lines += [" return -1;", "}"]
    return "\n".join(lines) + "\n"
