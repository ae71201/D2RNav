"""Replay the released T5 shaders at real window and scene-buffer sizes.

Run after particle/check.py. The only writable directory is particle/resolutions.
Native arbitrary pixel dimensions model manually resizing the window. A scissor
models a clipped output without pretending the viewport has moved.
"""

from dataclasses import asdict, dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys

import numpy as np
from PIL import Image

sys.dont_write_bytecode = True
if __package__:
    from .frames import FRAME, cases
else:
    from frames import FRAME, cases

SRC = Path(__file__).resolve().parent
BASE = SRC.parents[2] / "artifacts/WayfinderDual2"
T5 = BASE / "particle"
OUT = T5 / "resolutions"
MOD = BASE / "mods/D2RNavP/D2RNavP.mpq/data/hd"
PS = "ps_popcorn_uber_billboard_p.bin"


@dataclass
class Mode:
    name: str
    output: tuple
    internal: tuple
    zoom: float
    visible: tuple


def modes():
    def mode(w, h, sw=None, sh=None, zoom=1, visible=None, suffix=""):
        return Mode(f"{w}x{h}{suffix}", (w, h), (sw or w, sh or h), zoom,
                    visible or (0, 0, w, h))

    for w, h in [
        (800,450), (960,540), (1024,576), (1152,648), (1280,720), (1366,768),
        (1600,900), (1920,1080), (2560,1440), (3840,2160),
        (813,457), (987,553), (1137,639), (1193,617), (1279,719), (1281,721),
        (1365,767), (1437,809), (1599,899), (1601,901), (1919,1079),
        (800,600), (1024,768), (1280,800), (1440,900), (1920,1200),
        (2560,1080), (3440,1440), (5120,1440),
    ]:
        yield mode(w, h)
    for w,h,sw,sh in [
        (1920,1080,960,540), (1920,1080,1280,720),
        (2560,1440,1280,720), (2560,1440,1536,864), (2560,1440,1920,1080),
        (3840,2160,1280,720), (3840,2160,1920,1080), (3840,2160,2560,1440),
        (3840,2160,2880,1620), (3440,1440,1720,720),
    ]:
        yield mode(w, h, sw, sh, suffix=f"_from_{sw}x{sh}")
    for z in (.70, .85, 1.15, 1.35):
        yield mode(1920, 1080, zoom=z, suffix=f"_zoom{round(z*100)}")
    yield mode(1137, 639, visible=(47,28,1109,601), suffix="_trim")
    yield mode(2560, 1440, 1280, 720, visible=(88,40,2400,1300), suffix="_trim")
    yield mode(1920, 1080, visible=(880,0,1920,1080), suffix="_through_panel")


def prepare():
    OUT.mkdir(exist_ok=True, parents=True)
    report = json.loads((T5 / "report.json").read_bytes())
    pack = (MOD / "shaders" / PS).read_bytes()
    if sha256(pack).hexdigest() != report["shader_sha256"]:
        raise ValueError("T5 deployment differs from the verified build")
    def word(pos):
        return struct.unpack_from("<I", pack, pos)[0]
    prm = pack.index(b"PRM[PRM[")
    pos = prm + word(prm+20) + word(prm+28+4*3591)
    if pack[pos+92:pos+word(pos+24)] != (T5 / "fixture/ps3591.dxbc").read_bytes():
        raise ValueError("Unexpected guide-panel permutation")
    captures = [(BASE / f"{key}.bin").read_bytes() for key in ("frames", "extra")]
    for key, raw in zip(("frames", "extra"), captures, strict=True):
        if sha256(raw).hexdigest() != report[key + "_sha256"]:
            raise ValueError(f"Changed capture: {key}")

    samples = {row.name:row for row in cases(*captures)}
    inputs = {"stock": "area6", "town": "area1", "empty": "area73", "busy": "area6",
              "one": "area59", "three": "area102", "four": "area6", "five": "area76",
              "six": "area80", "hole": "extra66", "eight": "mask255"}
    selected = {key:samples[name] for key,name in inputs.items()}
    (OUT / "records.txt").write_text("\n".join(inputs)+"\n", encoding="ascii")
    (OUT / "records.bin").write_bytes(b"".join(row.data for row in selected.values()))
    lines = []
    for m in modes():
        values = [m.name, *m.output, *m.internal, m.zoom, *m.visible]
        lines.append(" ".join(map(str, values)))
    (OUT / "sizes.txt").write_text("\n".join(lines)+"\n", encoding="ascii")
    return report["shader_sha256"], selected


def compile_test():
    # Reuse only the tested draw setup and bindings, excluding its fixed-size
    # screenshots, timings, UI samples and reference-case iteration.
    source = (T5 / "draw.cpp").read_text(encoding="utf-8")
    def section(first, last):
        start = source.index(first)
        return source[start:source.index(last, start)]
    preamble = source[:source.index("int main(")].replace("constexpr int W=1920,H=1080;", "int W,H;")
    setup = section("    ComPtr<ID3D11VertexShader> modelVS", "    const path bundle=")
    setup = setup.replace("bool scaled=argc==3;int sw=scaled?1280:W,sh=scaled?720:H;", "")
    geometry = (section("    auto copy=", "    uint32_t zero[4]") +
                section("    auto texture=", "    auto actor=") +
                '    auto actor=texture("../mods/D2RNavP/D2RNavP.mpq/data/hd/env/guide_panel/textures/e.texture");\n' +
                section("    auto vertex=", "    auto panel="))
    pattern = section("    std::vector<Color> pattern(", "    int comparisons=")
    projection = section("        UINT stride=112", "            ctx->PSSetShaderResources(13,1,ordinary?")
    projection = projection.replace("candidate?modelPS.Get():original.Get()", "modelPS.Get()")
    compose = section("        ctx->OMSetRenderTargets(1,dest.", "        return copy(dest);")
    driver = (SRC / "resolutions.inl").read_text(encoding="utf-8")
    for key, chunk in (("setup", setup), ("geometry", geometry), ("pattern", pattern),
                       ("projection", projection), ("compose", compose)):
        driver = driver.replace(f"@{key}@", chunk)
    (OUT / "probe.cpp").write_text(preamble + driver, encoding="utf-8")
    for name in ("device.inl", "blend.inl"):
        shutil.copyfile(T5 / name, OUT / name)
    script = (T5 / "build.cmd").read_text(encoding="ascii").replace("draw.", "probe.")
    (OUT / "probe.cmd").write_text(script, encoding="ascii")
    subprocess.run(["cmd", "/c", "probe.cmd"], cwd=OUT, check=True)


def replay(adapter):
    root = OUT / adapter
    for mode in modes():
        (root / mode.name).mkdir(exist_ok=True, parents=True)
    with (root / "draw.log").open("wb") as log:
        subprocess.run([OUT / "probe.exe", adapter], cwd=T5, stdout=log, check=True)


def raw_crop(root, mode, label):
    w, h = mode.output
    width = (1098*w + 1919)//1920 - 822*w//1920
    height = (430*h + 1079)//1080 - 258*h//1080
    return np.fromfile(root / mode.name / (label + ".rgba"), dtype=np.uint8).reshape(height, width, 4)


def check_cells(mode, stock, image, n):
    """Detect clipping separately from presence. A visible glyph can still be illegible."""
    w, h = mode.output
    dx = (np.arange(stock.shape[1]) + 822*w//1920 + .5) * 1920/w - 960
    dy = (np.arange(stock.shape[0]) + 258*h//1080 + .5) * 1080/h - .347*1080
    changed = (image != stock).any(axis=2)
    brighter = (image[:,:,:3].astype(int) - stock[:,:,:3]).max(axis=2) > 36
    rows = (n+1)//2
    y0 = 0 if rows == 1 else -17-34*(rows-2)
    covered, arrows, text = [], [], []
    for i in range(n):
        x = dx - (0 if i%2 == 0 and i == n-1 else (60 if i%2 else -60))
        y = dy - y0 - 34*(i//2)
        inside = np.ix_(abs(y)<12, abs(x)<54)
        arrow = np.ix_(abs(y)<12, (x > -56) & (x < -30))
        letters = np.ix_(abs(y)<12, (x >= -26) & (x < 55))
        covered.append(round(float(changed[inside].mean()), 4))
        arrows.append(int(brighter[arrow].sum()))
        text.append(int(brighter[letters].sum()))
    return dict(min_coverage=min(covered), arrow_ink_px=min(arrows),
                label_ink_px=min(text), cropped_slots=[i for i,v in enumerate(covered) if v<.98],
                missing_slots=[i for i,v in enumerate(covered) if v==0])


def summarize(adapter, selected):
    root = OUT / adapter
    lines = (root / "draw.log").read_text(encoding="utf-8").splitlines()
    device = re.fullmatch(r"adapter (\w+):(\w+) (.+)", lines[0])
    if not device or device[1] != {"intel":"8086", "nvidia":"10de"}[adapter]:
        raise ValueError(f"Unexpected device {lines[0]}")
    observed = {}
    for line in lines[1:]:
        _, mode, label, pixels, outside = line.split()
        observed[mode,label] = (int(pixels),int(outside))
    profiles = {}
    for mode in modes():
        stock = raw_crop(root, mode, "stock")
        details = {}
        for label, row in selected.items():
            count, outside = observed[mode.name,label]
            if outside:
                raise ValueError(f"Unexpected changes outside the panel crop: {mode.name} {label}")
            details[label] = dict(changed=count, outside=outside)
            if label in ("stock","town","empty","busy"):
                if count:
                    raise ValueError(f"Unexpected overlay: {mode.name} {label}")
                continue
            if not count:
                raise ValueError(f"No panel: {mode.name} {label}")
            image = raw_crop(root, mode, label)
            details[label].update(check_cells(mode,stock,image,row.count))
            if label in ("four","six","eight","three"):
                Image.fromarray(image[:,:,:3]).save(root / mode.name / (label+".png"))
        mode_result = asdict(mode)
        mode_result["cards"] = details
        mode_result["cropped"] = [k for k,v in details.items() if v.get("cropped_slots")]
        mode_result["missing_ink"] = [k for k,v in details.items() if v.get("arrow_ink_px")==0 or v.get("label_ink_px")==0]
        profiles[mode.name] = mode_result
    return dict(gpu=device[3], vendor=device[1], device=device[2],
                frames=len(observed), modes=profiles)


def compare():
    comparisons = {}
    for mode in modes():
        peaks = []
        for label in ("one","three","four","five","six","hole","eight"):
            a, b = (raw_crop(OUT / device, mode, label) for device in ("nvidia","intel"))
            peaks.append(np.abs(a.astype(int) - b).max(axis=2))
        errors = np.stack(peaks)
        comparisons[mode.name] = dict(max_channel_delta=int(errors.max()),
                                      pixels_over_2=int((errors>2).sum()), pixels=int(errors.size))
    return comparisons


if __name__ == "__main__":
    digest, selected = prepare()
    compile_test()
    summary = dict(shader_sha256=digest, output_sizes=len(list(modes())), cases_per_size=len(selected))
    for adapter in ("nvidia", "intel"):
        replay(adapter)
        summary[adapter] = summarize(adapter, selected)
        print(summary[adapter]["gpu"], summary[adapter]["frames"], "frames")
        for item in summary[adapter]["modes"].values():
            if item["cropped"] or item["missing_ink"]:
                print(item["name"], "cropped", item["cropped"], "missing ink", item["missing_ink"])
    summary["cross_gpu"] = compare()
    (OUT / "report.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
