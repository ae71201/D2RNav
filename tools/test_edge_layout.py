"""Check Edge records in the 1920x1080 hardware replay used by nav_gpu."""
from math import dist
import struct


def check_layout(layout, count):
    """Undo the 20% inset for arrows only. Diamonds retain world projection."""
    left, top, right, bottom, bevel = 26., 26., 1894., 863.36, 1560.2
    # Captions remain full size on every side, including the top-right bevel.
    offsets = ((0., 42.), (0., -42.), (76.8, 0.), (-76.8, 0.))
    for i in range(count):
        at = 193 + i * 7
        side = layout[at] >> 10
        x, y, lx, ly, dx, dy = struct.unpack("<6f", struct.pack("<6I", *layout[at+1:at+7]))
        u, v = 960. + dx, 540. + dy
        visible = left <= u <= min(right, bevel + v) and top <= v <= bottom
        if visible:
            label_y = v + (34.8 if v < 70. else -34.8)
            label_x = min(max(u, 58.), 1862., bevel + label_y - 19.)
            if side != 4 or not dist((x, y, lx, ly), (u, v, label_x, label_y)) < .001:
                raise ValueError(f"Edge diamond or caption moved at record {i}")
            continue
        if side >= 4:
            raise ValueError(f"Offscreen target became a diamond at record {i}")
        # Crowded labels can move along a side but must remain on the perimeter.
        a, b = 960. + (x - 960.) / .8, 540. + (y - 540.) / .8
        errors = (b - top, b - bottom, a - left, a - min(right, bevel + b))
        if not abs(errors[side]) < .001 or not dist((lx - x, ly - y), offsets[side]) < .001:
            raise ValueError(f"Incorrect Edge inset or caption at record {i}")
