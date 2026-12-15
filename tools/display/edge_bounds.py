"""Portable limits for D2RNavM's frame, independent of the current preview size."""
from math import floor

RANGE = (70, 160)
GUARD = 14 + 24  # Marker and AA reach, then a clear gutter in design pixels.
# View coordinates divided by clamp(height/1080, .8, 2.5). The extremes
# cover every supported output including 640x480 and 3440x1440.
#  min, max, M fraction, cap, centre bias
_AXES = ((800, 2580, .24, 428, 2), (600, 1080, .255, 253, -8))


def _axis(size, axis, percent):
    _, _, fraction, cap, _ = _AXES[axis]
    radius = min(fraction * size - 16, cap) * percent / 100
    # At the stock projection four subtiles can cover 4*sqrt(2)*28.8
    # design pixels along X at 1080p and half that along Y. Use H<=.75W
    # to keep the offsets independently adjustable at all supported aspects.
    player = (min(164, .114 * size) if axis == 0 else .076 * size) + 2
    margin = max(0, min(radius - player, size / 2 - radius - GUARD))
    return radius, margin


def _offset_bounds(axis, percent):
    low, high, fraction, cap, bias = _AXES[axis]
    # On each side of the cap the two limits divided by the viewport
    # dimension are of the form a + b / size. Each reaches its minimum
    # at an endpoint. Include both the M cap and the player cap.
    minima = [500, 500]
    for size in (low, (cap + 16) / fraction, high, 164 / .114 if axis == 0 else low):
        _, margin = _axis(size, axis, percent)
        for i, room in enumerate((margin + bias, margin - bias)):
            minima[i] = min(minima[i], floor(1000 * room / size))
    return -minima[0], minima[1]


def offset_limits(style):
    """Return safe inclusive intervals in thousandths of the viewport."""
    return {"offset" + suffix: _offset_bounds(i, style["range" + suffix])
            for i, suffix in enumerate("XY")}


def geometry(style, width, height):
    """Return the effective centre and radii in physical output pixels."""
    scale = min(2.5, max(.8, height / 1080))
    centres, radii = [], []
    for i, (suffix, pixels) in enumerate(zip("XY", (width, height))):
        size = pixels / scale
        radius, margin = _axis(size, i, style["range" + suffix])
        shift = _AXES[i][4] + style["offset" + suffix] * size / 1000
        centres.append(pixels / 2 + scale * min(margin, max(-margin, shift)))
        radii.append(scale * radius)
    return (*centres, *radii)
