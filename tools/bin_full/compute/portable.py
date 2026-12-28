"""Specialize shared navigation and monster layouts for the portable editor."""

from hashlib import sha256
import re
import struct
import subprocess

from scripts.wayfinder.core.shad import replace_permutation, u32

BIN = "data/hd/shaders/cs_light_bin_c.bin"
GRID = "data/hd/shaders/cs_light_grid_c.bin"
OPTIONS = b"__BIN_LAYOUT__"
CAPTION_W = b"__BIN_CAPTION_W__"
CAPTION_H = b"__BIN_CAPTION_H__"
TITLES = b"__MONSTER_TITLES__"
COW = b"__COW_CACHE__"
DEFAULT_TITLES = (1,) * 16 + (0,) + (1,) * 4


def caption_table(widths):
    """Read the UI metrics once. BIN stores 176 width bytes then 176 height bytes."""
    cells = [int(v) for v in re.findall(r"(\d+)u", widths.split("};")[0])]
    if len(cells) != 176 or any(v > 0xffff for v in cells):
        raise ValueError("导航标签尺寸表应有 176 项，每项宽高各占一个字节")
    return bytes(v & 255 for v in cells) + bytes(v >> 8 for v in cells)


def caption_hlsl(widths):
    """Keep the UI's uint4 input format out of the compute shader."""
    sizes = caption_table(widths)
    tables = []
    for name, offset in (("captionW", 0), ("captionH", 176)):
        words = struct.unpack_from("<44I", sizes, offset)
        values = ",".join(f"{word}u" for word in words)
        tables.append(f"static const uint {name}[44]={{{values}}};\n")
    return "".join(tables)


def caption_literals(sizes):
    if len(sizes) != 352:
        raise ValueError("BIN 标签表与编辑器版本不匹配")
    # DXC prints i32 literals in signed decimal, including packed widths >= 128.
    return tuple(b", ".join(f"i32 {n}".encode() for n in struct.unpack_from("<44i", sizes, offset))
                 for offset in (0, 176))


def specialize(template, options, sizes, *, walking=False):
    x, y, bottom = options
    if not (10 <= x <= 100 and 10 <= y <= 100 and 0 <= bottom <= 440):
        raise ValueError("导航布局超出范围")
    if template.count(OPTIONS) != int(not walking) or any(
            template.count(key) != 1 for key in (CAPTION_W, CAPTION_H)):
        raise ValueError("BIN 导航模板与编辑器版本不匹配")
    packed = str(x | (y << 8) | (bottom << 16)).encode()
    w, h = caption_literals(sizes)
    return template.replace(OPTIONS, packed).replace(CAPTION_W, w).replace(CAPTION_H, h)


def monster_layout(template, cells, cow):
    if (template.count(TITLES) != 1 or template.count(COW) not in (1, 2)
            or len(cells) != 21 or any(type(n) is not int or not 0 <= n <= 6 for n in cells)):
        raise ValueError("怪物标签尺寸或计算模板无效")
    sizes = b", ".join(f"i32 {n}".encode() for n in cells)
    return template.replace(TITLES, sizes).replace(COW, b"1" if cow else b"0")


def assemble(blob, source, work, assets):
    (work / "bin.ll").write_bytes(source)
    assets = assets.resolve()
    proc = subprocess.run(
        [assets / "shader_tool.exe", "assemble", "bin.ll", "bin.dxil", assets],
        cwd=work, capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW, timeout=90,
    )
    if proc.returncode:
        raise RuntimeError("计算着色器编译失败 " + proc.stderr.decode(errors="replace")[-400:])
    table = blob.index(b"PRM[PRM[")
    start = table + u32(blob, table + 20) + u32(blob, table + 28) + 92
    code = (work / "bin.dxil").read_bytes()
    return replace_permutation(blob, code, sha256(blob[start:]).hexdigest())


def compile_bin(archive, s, widths, work, assets, cells=DEFAULT_TITLES):
    full = s["monsters"]
    walking = s["mode"] == "Map" and s.get("walking", False) and s.get("navigation", True)
    blob = archive.read("mod/" + BIN if full else "bin_navigation.bin")
    defaults = (80, 80, 240)
    options, sizes = defaults, archive.read("bin_sizes")
    if s["mode"] in ("Full", "Map"):
        options = s["rangeX"], s["rangeY"], s["bottom"]
        sizes = caption_table(widths)
    cow = s.get("cowCache", True)
    if not walking and (not full or (tuple(cells) == DEFAULT_TITLES and cow)) and (
            options == defaults and sizes == archive.read("bin_sizes")):
        return blob
    template = archive.read(("walk" if walking else "bin") + ("_full.ll" if full else "_only.ll"))
    if full:
        template = monster_layout(template, cells, cow)
    return assemble(blob, specialize(template, options, sizes, walking=walking), work, assets)


def compile_grid(archive, s, cells, work, assets):
    if not s["monsters"]:
        return archive.read("grid_navigation.bin")
    blob = archive.read("mod/" + GRID)
    if tuple(cells) == DEFAULT_TITLES and s["cowCache"]:
        return blob
    template = monster_layout(archive.read("grid_full.ll"), cells, s["cowCache"])
    return assemble(blob, template, work, assets)
