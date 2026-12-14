"""Build the HD display tables from the verified WayfinderSeedT3/W3.1 routes.

The HD producer retains its own slot order. Only the reader includes these
tables. In particular, a suppressed destination must leave a hole in the row.
"""

from collections import Counter
import json
from pathlib import Path
import re

from PIL import Image, ImageDraw, ImageFont


ARTIFACTS = Path(__file__).resolve().parents[2] / "artifacts"
HD = ARTIFACTS / "WayfinderHD13"
T3 = ARTIFACTS / "WayfinderSeedT3"
W31 = ARTIFACTS / "WayfinderW31"
RESERVED = (0, 146, 147, 148, 149)


def uints(source: str, name: str, size: int) -> list[int]:
    match = re.search(rf"\b{name}\[{size}\]\s*=\s*\{{([^}}]+)\}}", source)
    if not match:
        raise ValueError(f"Missing {name}[{size}]")
    values = [int(x.strip().removesuffix("u")) for x in match[1].split(",")]
    if len(values) != size:
        raise ValueError(f"{name} has {len(values)} entries, expected {size}")
    return values


def read_names(atlas: str) -> list[str]:
    names = []
    for line in (W31 / "labels.txt").read_text(encoding="utf-8").splitlines():
        idx, text = line.split(" ", 1)
        if int(idx) != len(names):
            raise ValueError(f"Out of order label {idx}")
        names.append(text)
    # The T3 atlas stores four centered glyph indices and one width per label.
    glyphs = [" "] + sorted(set("".join(names)))
    words = uints(atlas, "wordsById", 173)
    widths = uints(atlas, "widths", 173)
    for idx, (name, word, width) in enumerate(zip(names, words, widths, strict=True)):
        decoded = "".join(glyphs[k] for k in word.to_bytes(4, "little")).strip()
        if decoded != name or width != len(name):
            raise ValueError(f"T3 glyph mismatch for label {idx}")
    # Keep all target IDs stable, but omit the former status strings from
    # both products, even if a corrupt record ever refers to a reserved ID.
    for idx in RESERVED:
        names[idx] = ""
    return names


def particle_atlas() -> str:
    """Keep T3's glyph pixels, dropping unused glyphs and remapping indices."""
    source = (T3 / "atlas.hlsli").read_text(encoding="ascii")
    names = read_names(source)
    words = uints(source, "wordsById", 173)
    rows = re.findall(r"uint4\([^)]+\)", source)
    visible = [word.to_bytes(4, "little") if name else bytes(4)
               for word, name in zip(words, names, strict=True)]
    used = sorted({0, *b"".join(visible)})
    index = {old: new for new, old in enumerate(used)}
    packed = [int.from_bytes(bytes(index[b] for b in word), "little") for word in visible]
    glyphs = [rows[old * 10 + y] for old in used for y in range(10)]
    return (uint_table("targets", uints(source, "targets", 40))
            + uint_table("wordsById", packed)
            + uint_table("widths", list(map(len, names)))
            + f"static const uint4 glyphs[{len(glyphs)}]={{\n"
            + ",\n".join(glyphs) + "};\n")


def uint_table(name: str, values: list[int]) -> str:
    data = ",".join(f"{v}u" for v in values)
    return f"static const uint {name}[{len(values)}]={{{data}}};\n"


def expanded(level: int, slots: list[int]) -> list[int]:
    # Extra display slots in HD's compose pass. The two instances of a label
    # can refer to different entrances and must both participate in layout.
    if level in (76, 78):
        return slots + [78 if level == 76 else 77]
    if level in (80, 81):
        return slots + [92, level - 1]
    if level == 92:
        return slots + [80]
    return slots


def catalog(hd: Path = HD) -> tuple[list[str], list[dict]]:
    atlas = (T3 / "atlas.hlsli").read_text(encoding="ascii")
    names = read_names(atlas)
    act1 = uints(atlas, "targets", 40)
    legacy = uints((hd / "labels.hlsli").read_text(encoding="ascii"), "targets", 137)
    removed, changes = json.loads((W31 / "changes.json").read_bytes())
    # HD uses the Tristram ID for the stones. T3 has a dedicated label.
    corrected = {(4, 38): 140, **{(int(k), old): new for k, (old, new, _) in changes.items()}}
    routes = json.loads((W31 / "directions.json").read_bytes())
    if [r["id"] for r in routes] != list(range(1, 137)):
        raise ValueError("Expected all scenes 1..136 in order")
    scenes = []
    for scene in routes:
        level = scene["id"]
        source = list(legacy[level].to_bytes(4, "little"))
        slots = [
            0 if f"{level:03d}→{tid:03d}" in removed else corrected.get((level, tid), tid)
            for tid in source
        ]
        if level <= 39 and bytes(slots) != act1[level].to_bytes(4, "little"):
            raise ValueError(f"T3 act 1 slot mismatch in scene {level}")
        display = expanded(level, slots)
        targets = scene["targets"]
        if Counter(filter(None, display)) != Counter(t["tid"] for t in targets):
            raise ValueError(f"HD and W3.1 target multiplicities differ in scene {level}")
        flags = {}
        for t in targets:
            tid = t["tid"]
            if t["wrong"] or not names[tid] or t["label"] != names[tid]:
                raise ValueError(f"Unverified route {t['key']}")
            if flags.setdefault(tid, t["approx"]) != t["approx"]:
                raise ValueError(f"Ambiguous approximation flags for {t['key']}")
        mask = sum(1 << i for i, tid in enumerate(display) if flags.get(tid))
        scenes.append({
            "level": level,
            "name": scene["name"],
            "hdInput": source,
            "display": display,
            "labels": [names[tid] if tid else "" for tid in display],
            "approximateMask": mask,
            "minTargets": scene["lo"],
            "maxTargets": scene["hi"],
            "conditions": {t["tid"]: t["cond"] for t in targets if t["cond"] != "常规"},
        })
    return names, scenes


def labels_hlsl(scenes: list[dict]) -> str:
    # Four 8-bit IDs per level, four 8-bit display masks per uint.
    words = [0] + [int.from_bytes(bytes(row["display"][:4]), "little") for row in scenes]
    masks = bytes([0] + [row["approximateMask"] for row in scenes])
    packed = [int.from_bytes(masks[i:i+4], "little") for i in range(0, len(masks), 4)]

    return uint_table("targets", words) + uint_table("approximateByFour", packed) + """\
uint approximateMask(uint level) {
    return (approximateByFour[level >> 2] >> (8u * (level & 3u))) & 255u;
}
"""


def font_hlsl(names: list[str]) -> str:
    """HD graphics.py's 64x18, 2-bit rows. All T3 names fit without scaling."""
    font = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 16)
    rows = []
    for name in names:
        if len(name) > 4:
            raise ValueError(f"Name exceeds four glyphs: {name}")
        pic = Image.new("L", (64, 18))
        left, top, right, bottom = font.getbbox(name)
        ImageDraw.Draw(pic).text(
            ((64-left-right)//2, (18-top-bottom)//2), name, font=font, fill=255
        )
        for y in range(18):
            words = []
            for col in range(4):
                word = sum(
                    ((pic.getpixel((16*col+x, y))*3+127)//255) << (2*x) for x in range(16)
                )
                words.append(f"{word}u")
            rows.append("uint4(" + ",".join(words) + ")")
    return ('#include "labels.hlsli"\n' + f"static const uint4 fontRows[{len(rows)}]={{\n"
            + ",\n".join(rows) + "};\n")


def build(output: Path, hd: Path = HD) -> None:
    names, scenes = catalog(hd)
    files = {
        "labels.hlsli": labels_hlsl(scenes),
        "font.hlsli": font_hlsl(names),
        "names.json": json.dumps(names, ensure_ascii=False) + "\n",
        "mapping.json": json.dumps(scenes, ensure_ascii=False, indent=2) + "\n",
    }
    output.mkdir(parents=True, exist_ok=True)
    for name, body in files.items():
        (output / name).write_text(body, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    build(ARTIFACTS / "WayfinderSplit" / "catalog")
