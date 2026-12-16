"""Check the centre projection independently of the compiled Edge pass."""
from math import dist, hypot, isfinite
import struct


def check_layout(layout, count):
    marks = []
    for i in range(count):
        at = 193 + i * 7
        x, y, lx, ly, dx, dy = struct.unpack("<6f", struct.pack("<6I", *layout[at+1:at+7]))
        ratio = max(abs(dx)/428., abs(dy)/253.)
        pin = ratio <= 1.
        if bool(layout[at] & 1024) != pin:
            raise ValueError(f"Edge marker type at {i}")
        mx, my = dx/max(1., ratio), dy/max(1., ratio)
        if not pin:
            length = hypot(dx, dy)
            for _ in marks:
                if all(dist((mx, my), other) >= 21. for other in marks):
                    break
                mx -= dx/length*22.
                my -= dy/length*22.
        marks.append((mx, my))
        if not dist((x, y), (962.+mx, 532.+my)) < .002:
            raise ValueError(f"Edge bearing or centre at {i}")
        if not all(map(isfinite, (lx, ly))) or abs(lx-962.) > 428.01 or abs(ly-532.) > 253.01:
            raise ValueError(f"Edge caption outside projection at {i}")
