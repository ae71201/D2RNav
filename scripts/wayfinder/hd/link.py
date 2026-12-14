"""Build the HD graphics passes against stock SM5 permutations, without a CS."""

from copy import deepcopy
import json
from pathlib import Path
import re
import shutil
import sys

SRC = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(SRC.parent))
import catalog

HD = catalog.HD
OUT = HD.parent / "WayfinderDual2" / "hd"
FIXTURE = OUT / "clean-fixture"
SHADERS = OUT / "shaders"
BILL = "ps_popcorn_uber_billboard_p.bin"
RESOLVE = "ps_transparent_resolve.bin"
COMPOSE = "ps_compose_p.bin"

# Import only the standalone compiler, SHAD utilities and chroma correction.
# Neither graphics.py (creates a mod) nor make.py (runs on import) is loaded.
sys.path.insert(0, str(HD))
import build
import edge
import gen
from build import fp, part, repack, sp


def bytecode(source, name, defines=()):
    return sp.parts(gen.compile_shader(OUT / source, "ps_5_0", name, defines))


def prefix(source, name, defines=()):
    version, decl, code = bytecode(source, name, defines)
    end = next(j for j, op in enumerate(code) if fp(12345.625) in op)
    assert code[-1] == [0x100003e] and all(fp(12345.625) in op for op in code[end:-1])
    return version, decl, code[:end]


def attach(native, snippet):
    version, decl, tail = sp.parts(native)
    v, resources, body = snippet
    assert v == version
    for item in resources:
        op = item[0] & 2047
        if op == 53:  # immediate constants
            assert not any(d[0] & 2047 == 53 for d in decl)
            decl.insert(1, item)
        elif op == 105:  # indexable temporary
            decl.append(item)
        elif op == 104:
            sp.set_temps(decl, item[1])
        elif op != 106:
            assert any(d[0] & 2047 == op and d[2] == item[2]
                       and (d[1] & item[1] & 240) == (item[1] & 240)
                       and (op != 89 or d[3] >= item[3]) for d in decl), item
    return sp.replace_code(native, version, decl, body + tail)


def redirect(ops, reg):
    result = deepcopy(ops)
    for op in result:
        if len(op) > 2 and (op[1] & 0xffffff0f) == 0x102002:
            assert op[2] == 0
            op[1] -= 0x2000
            op[2] = reg
    return result


def composite(native, i, overlay):
    # Same output blend and alpha as HD make.py. Keep the projected color
    # separate until the stock pass has evaluated the scene and the UI.
    v, resources, code = overlay
    assert code[-1] == [0x100003e] and sum(op[0] & 2047 == 62 for op in code) == 1
    stub = attach(native, (v, resources, []))
    _, decl, base = sp.parts(edge.edge(native, stub, i))
    ink = next(x[1] for x in decl if x[0] & 2047 == 104)
    scene = ink + 1
    sp.set_temps(decl, ink + 2)
    assert base[-2][1:3] == [0x102082, 0] and base[-3][1:3] == [0x102072, 0]
    ops = redirect(code[:-1], ink) + redirect(base[:-2], scene) + [
        [0x08000000, 0x100082, scene, 0x4001, fp(1.), 0x8010003a, 0x41, ink],
        [0x07000038, 0x100072, scene, 0x100246, scene, 0x100ff6, scene],
        [0x09000032, 0x102072, 0, 0x100246, ink, 0x100ff6, ink, 0x100246, scene],
    ] + base[-2:]
    return sp.replace_code(native, v, decl, ops)


def link():
    if not __debug__:
        raise RuntimeError("Run with Python assertions enabled")
    for folder in (FIXTURE, SHADERS):
        folder.mkdir(exist_ok=True, parents=True)
    gen.D = build.D = edge.D = OUT
    edge.block.cache_clear()
    sources = [path for path in SRC.glob("*.hlsl*") if not path.name.startswith("legacy_")]
    for path in [*sources, SRC.parent / "display.hlsli", SRC.parent / "receiver.hlsli",
                 SRC.parent / "core/contract.hlsli"]:
        shutil.copyfile(path, OUT / path.name)
    for name in ("ink.hlsli",):
        shutil.copyfile(HD / name, OUT / name)
    # Labels have a fixed slot identity in this version of the public contract.
    # Follow the core table verbatim, including repeated and conditional IDs.
    table = (SRC.parent / "core/map/targets.hlsli").read_text(encoding="ascii")
    labels, boundary, _ = table.partition("void assignTarget(")
    if not boundary or "uint tailIds(" not in labels:
        raise ValueError("Review core target table before linking HD")
    names = catalog.read_names((catalog.T3 / "atlas.hlsli").read_text(encoding="ascii"))
    (OUT / "font.hlsli").write_text(catalog.font_hlsl(names), encoding="ascii")
    (OUT / "labels.hlsli").write_text(labels, encoding="ascii")
    (OUT / "names.json").write_text(json.dumps(names, ensure_ascii=False), encoding="utf-8")

    variants = {}
    for two in (False, True):
        for hide in (False, True):
            defs = (["TWO=1"] if two else []) + (["HIDE=1"] if hide else [])
            variants[two, hide] = prefix("signal.hlsl", f"signal{int(two)}{int(hide)}", defs)

    def bill(native, i):
        if not (3456 <= i < 4032 and i % 24 >= 12):
            return native
        two = sum(item[0] & 2047 == 101 for item in sp.parts(native)[1]) == 2
        patched = attach(native, variants[two, (i % 144) // 24 < 2])
        (FIXTURE / f"ps{i}.dxbc").write_bytes(patched)
        return patched

    raw, count = repack((HD / BILL).read_bytes(), bill)
    assert count == 288
    (SHADERS / BILL).write_bytes(raw)
    (OUT / "carrierPS.cso").write_bytes(part(raw, 3591))
    del raw

    # The resolve pass also needs the unscaled UV from the HD vertex shader.
    # Retain that input signature, discarding all previous PS instructions.
    template = (HD / "clean-fixture/resolve0.dxbc").read_bytes()
    _, decl, _ = sp.parts(template)
    native = (HD / RESOLVE).read_bytes()
    v, _, tail = sp.parts(part(native, 0))
    decl = [d for d in decl if d[0] & 2047 not in (53, 105)]
    base = sp.replace_code(template, v, decl, tail)
    shader = attach(base, prefix("trace.hlsl", "resolve"))
    asm = (OUT / "resolve.asm").read_text(encoding="ascii")
    # Both screen and texture derivatives must run on the whole quad.
    if asm.rindex("deriv_") > asm.index("if_"):
        raise ValueError("FXC moved a UV derivative inside a divergent branch")
    assert sp.parts(shader)[2][-len(tail):] == tail
    package, count = repack(native, lambda b, i: shader)
    assert count == 1
    (SHADERS / RESOLVE).write_bytes(package)
    (FIXTURE / "resolve0.dxbc").write_bytes(part(package, 0))
    vs = "vs_transparent_resolve.bin"
    package, count = repack((HD / vs).read_bytes(), lambda b, i: part((HD / "vs_compose_v.bin").read_bytes(), 0))
    assert count == 1 and part(package, 0) == (HD / "clean-fixture/vsresolve.dxbc").read_bytes()
    (SHADERS / vs).write_bytes(package)
    (FIXTURE / "vsresolve.dxbc").write_bytes(part(package, 0))

    variants = [bytecode("compose.hlsl", "overlay0"),
                bytecode("compose.hlsl", "overlay1", ["AUX=1"])]
    native = (HD / COMPOSE).read_bytes()
    package, count = repack(native, lambda b, i: composite(b, i, variants[i in (0, 3)]))
    assert count == 6
    (SHADERS / COMPOSE).write_bytes(package)
    for i in range(6):
        (FIXTURE / f"compose{i}.dxbc").write_bytes(part(package, i))
    full = bytecode("compose.hlsl", "full", ["FULL_LAYOUT=1"])
    (OUT / "full.dxbc").write_bytes(composite(part(native, 1), 1, full))
    for path in FIXTURE.glob("*.dxbc"):
        blob = path.read_bytes()
        assert blob[4:20] == sp.checksum(blob), path
    stats = {}
    for name in ("ch0", "ch1", "full", "overlay0", "overlay1", "resolve",
                 "signal00", "signal01", "signal10", "signal11"):
        path = OUT / f"{name}.asm"
        text = path.read_text(encoding="ascii")
        stats[path.stem] = {k: int(re.search(rx, text)[1]) for k, rx in [
            ("instructions", r"Approximately (\d+) instruction"), ("temps", r"dcl_temps (\d+)")]}
    (OUT / "compiled.json").write_text(json.dumps(stats, indent=2))
    print(f"HD -- 288 carrier, 2 resolve, 6 compose. Graphics only: {SHADERS}")


if __name__ == "__main__":
    link()
