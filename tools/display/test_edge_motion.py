"""Replay the Stony Field crossing with the built Edge Resolve shader."""
from math import dist
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile
import sys

from PIL import ImageChops, ImageDraw

import render


def crossing(package):
    with ZipFile(package) as archive:
        raw = archive.read("mods/D2RNavEdge/D2RNavEdge.mpq/data/hd/shaders/ps_transparent_resolve.bin")
    shader = raw[raw.index(b"DXBC"):]
    for t in range(-16, 20):
        # Synthetic relative positions, not a recorded guide buffer. The
        # player moves diagonally, shifting the diamond 6.4 px per step.
        points = [(3, -88-t, -139+t), (10, -5-t, -180+t),
                  (140, -8-t, -107+t), (167, -5-t, -26+t)]
        with patch.object(render, "SHOWCASE", points):
            frame = bytearray(render.capture("edge", "showcase"))
        frame[4*(4+225)+2] = 0  # No approximate fifth slot.
        with patch.object(render, "capture", return_value=bytes(frame)):
            image = render.render_rgb(shader, "edge", "showcase", 1920, 1080, background="flat")
        # Isolate the quest ink and exclude the diamond itself.
        r, _, b = image.crop((950, 245, 1420, 450)).split()
        mask = ImageChops.subtract(r, b).point(lambda value: 255 if value > 60 else 0)
        x = 962 - 950 + 3.2*(99-2*t)
        y = 532 - 245 - 1.6*115
        ImageDraw.Draw(mask).rectangle((x-11, y-11, x+11, y+11), 0)
        box = mask.getbbox()
        if not box:
            raise ValueError(f"Missing Cairn Stones at step {t}")
        left, top, right, bottom = box
        yield (left+right)/2, (top+bottom)/2


if __name__ == "__main__":
    default = Path(__file__).resolve().parents[2] / "artifacts/build/edge/D2RNavEdge.zip"
    positions = list(crossing(sys.argv[1] if len(sys.argv) > 1 else default))
    peak = max(map(dist, positions, positions[1:]))
    print(f"{len(positions)} frames, maximum label step {peak:.2f} px")
    if peak > 7.5:  # Allow one raster pixel of rounding.
        raise SystemExit("Cairn Stones jumped during the crossing")
