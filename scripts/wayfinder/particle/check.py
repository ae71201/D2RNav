"""Build the public-contract particle PS and replay the core captures, off game."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys

sys.dont_write_bytecode = True
if __package__:
    from .frames import Case, FRAME, cases
    from .typeface import atlas
else:
    from frames import Case, FRAME, cases
    from typeface import atlas


SRC = Path(__file__).resolve().parent
ART = SRC.parents[2] / "artifacts"
T3 = ART / "WayfinderSeedT3"
DUAL = ART / "WayfinderDual"
CAPTURES = ART / "WayfinderDual2"
OUT = CAPTURES / "particle"
PS = "ps_popcorn_uber_billboard_p.bin"


def compile_particles(legacy=False, modern=True):
    # Import the existing SM5 packer read-only. It has separate globals for
    # the intermediate compiler files, the source inputs and the output pack.
    sys.path.insert(0, str(T3))
    sys.path.insert(0, str(SRC.parent))
    from catalog import particle_atlas
    import gen
    import pack

    inputs = ([SRC / "legacy_t3.hlsli"] if legacy else
              [SRC / "guide.hlsli", SRC.parent / "receiver.hlsli",
               SRC.parent / "core" / "contract.hlsli"])
    for path in [SRC / "arrow.hlsl", SRC / "station.hlsli", SRC.parent / "display.hlsli",
                 *inputs, *T3.glob("stock*.dxbc")]:
        shutil.copyfile(path, OUT / path.name)
    (OUT / "atlas.hlsli").write_text(atlas() if modern else particle_atlas(), encoding="ascii")

    baseline = OUT / "original"
    baseline.mkdir(exist_ok=True)
    gen.D = baseline
    for two in (0, 1):
        for hide in (0, 1):
            name = f"ps{two}{hide}"
            defs = (["TWO=1"] if two else []) + (["HIDE=1"] if hide else [])
            data = gen.compile_shader(T3 / "arrow.hlsl", "ps_5_0", name, defs)
            if data != (T3 / f"{name}.cso").read_bytes():
                raise ValueError("Compiler output differs from T3 for " + name)

    pack.D = gen.D = pack.sh = OUT
    pack.native = lambda name: (T3 / (name + ".bin")).read_bytes()
    if legacy or modern:
        define = "T5=1" if modern else "T3_REPLAY=1"
        pack.compile_shader = lambda source, target, name, defs: gen.compile_shader(
            source, target, name, [*defs, define])
    pack.graphics()  # No compute shader or install step.
    raw = (OUT / PS).read_bytes()
    for i in range(3456, 4032):
        if i % 24 >= 12:
            (OUT / "fixture" / f"ps{i}.dxbc").write_bytes(pack.part(raw, i))
    if modern:
        # The guide_panel material uses Transparent.Type 3, permutation 3591.
        # Exercise the game's own resolve shader; the mod doesn't replace it.
        stock = (ART / "WayfinderHD13" / "ps_transparent_resolve.bin").read_bytes()
        (OUT / "resolve.dxbc").write_bytes(pack.part(stock, 0))
        baseline = DUAL / "particle"

    def profile(path):
        asm = path.read_text(encoding="ascii")
        return {
            "slots": int(re.search(r"Approximately (\d+) instruction", asm)[1]),
            "temps": int(re.search(r"dcl_temps (\d+)", asm)[1]),
            "unconditional_mask_samples": len(re.findall(r"^sample_l_", asm, re.MULTILINE)),
        }

    return {p.stem: {"old": profile(p), "new": profile(OUT / p.name)}
            for p in sorted(baseline.glob("ps??.asm"))}


def legacy_fixtures():
    # Append deterministic test inputs covering both banks, odd row counts,
    # approximate nearby targets, bad IDs, invalid modes, and stale seed data.
    recorded = (T3 / "diag.bin").read_bytes()
    field = list(struct.unpack_from("<1024I", recorded, 14 * 4096))
    field[239] = 80
    field[240] = 0
    field[242] = (100 << 16) + 100
    field[232] = 0b10101010
    output = bytearray(recorded)
    for n in range(1, 9):
        ids = bytes([102, 131, 38, 39, 20, 100, 108, 166][:n]).ljust(8, b"\0")
        field[235], field[229] = struct.unpack("<II", ids)
        for k in range(n):
            x, y = (100 + k, 100) if k < 2 else (45 + 16 * k, 142)
            field[(244 if k < 4 else 221) + k] = 1 + (y << 16) + x
        output.extend(struct.pack("<1024I", *field))
    for slot, value in [(229, 0xff00ad14), (225, 0), (226, 10001)]:
        broken = field.copy()
        broken[slot] = value
        output.extend(struct.pack("<1024I", *broken))
    # Everything below must be pixel-identical to the unmodified scene.
    hidden = len(output) // 4096
    for slot, value in [(243, 0), (243, 6), (216, 0), (217, 0), (218, 0), (238, 0),
                        (236, 0), (239, 0), (239, 137), (235, 0)]:
        broken = field.copy()
        broken[slot] = value
        output.extend(struct.pack("<1024I", *broken))
    for tid in [137, 138, 139, 146, 147, 148, 149, 163, 167, 168, 169, 170, 171, 172, 255]:
        broken = field.copy()
        broken[235], broken[229] = tid, 0
        output.extend(struct.pack("<1024I", *broken))
    for i, item in enumerate(FRAME.iter_unpack(output)):
        data = FRAME.pack(*item)
        n = 0 if i < 14 or i >= hidden else 4 if i == 14 else -1
        yield Case(f"area{i}", data, data, n)


def build_replay(legacy, intel=False, modern=True):
    # Keep the real T3 billboard, vertex permutations and UI. Compare full
    # render targets in memory, including alpha.
    if modern:
        for i in (3591, 3804):
            shutil.copyfile(DUAL / f"particle/fixture/ps{i}.dxbc", OUT / f"original/packed-{i}.cso")
    else:
        for path in T3.glob("packed-*.cso"):
            shutil.copyfile(path, OUT / "original" / path.name)
    for name in ("base-compose.dxbc", "motion.txt", "panel.sprite", "native.rgb"):
        shutil.copyfile(T3 / name, OUT / name)
    if legacy:
        samples = list(legacy_fixtures())
        timing = ["area0", "area14", "area22"]
    else:
        samples = list(cases((CAPTURES / "frames.bin").read_bytes(), (CAPTURES / "extra.bin").read_bytes()))
        timing = ["area1", "area6", "mask255"]
    initial = next(row for row in samples if row.name == timing[1])
    if initial.count != 4:
        raise ValueError("Expected a four-target motion fixture")
    (OUT / "bins3.bin").write_bytes(initial.data)
    (OUT / "reference.bin").write_bytes(initial.data if modern else initial.reference)
    (OUT / "candidate.bin").write_bytes(b"".join(row.data for row in samples))
    (OUT / "oracle.bin").write_bytes(b"".join(row.data if modern else row.reference for row in samples))
    names = ", ".join(json.dumps(row.name) for row in samples)
    counts = ", ".join(str(row.count) for row in samples)
    source = (T3 / "draw.cpp").read_text(encoding="utf-8")

    def replace(old, new):
        nonlocal source
        if source.count(old) != 1:
            raise ValueError("Unexpected T3 fixture: " + old[:60])
        source = source.replace(old, new)

    prefix = Path(os.path.relpath(ART, OUT)).as_posix()
    replace('int main(int argc,char** argv){', '#include "device.inl"\nint main(int argc,char** argv){')
    replace('check(D3D11CreateDevice(nullptr,D3D_DRIVER_TYPE_HARDWARE,nullptr,0,nullptr,0,D3D11_SDK_VERSION,&dev,nullptr,&ctx),"WARP");',
            f'createReplayDevice({str(intel).lower()}, &dev, &ctx);')
    source = source.replace("../PMDirect/", f"{prefix}/PMDirect/")
    source = source.replace('"mods/WayfinderSeedT3/', f'"{prefix}/WayfinderSeedT3/mods/WayfinderSeedT3/')
    start = source.index("    auto bench=")
    end = source.index("    auto texture=", start)
    source = source[:start] + """
    auto oracleBytes=readFile("reference.bin");
    auto input=srv(1024,oracleBytes.data());
    auto oracleBin=input, dataBin=bins;
#include "timing.inl"
""" + source[end:]
    replace("int comparisons=0,expected=0;", """
    int comparisons=0,expected=4,blank=0;
    Surface untagged=surface(1,1);
    ComPtr<ID3D11PixelShader> original;
    makePS("original/packed-3516.cso",&original);""")
    replace("modelPS.Reset();", """
    original.Reset();makePS("original/packed-3804.cso",&original);
    modelPS.Reset();""")
    replace("        const float clear[]", """
        ID3D11ShaderResourceView* nulls[3]={};
        auto render=[&](bool candidate){
        ctx->PSSetShaderResources(5,1,candidate?dataBin.GetAddressOf():oracleBin.GetAddressOf());
        const float clear[]""")
    replace("ID3D11ShaderResourceView* nulls[3]={};ctx->", "ctx->")
    replace("ctx->PSSetShader(modelPS.Get()", "ctx->PSSetShader(candidate?modelPS.Get():original.Get()")
    replace("station?wp.GetAddressOf():actor.GetAddressOf()",
            "ordinary?untagged.srv.GetAddressOf():station?wp.GetAddressOf():actor.GetAddressOf()")
    if not intel or modern:
        replace("ctx->Draw(4,0);", """
            if(candidate && (!strcmp(label,"%s") || !strcmp(label,"%s") ||
                             !strcmp(label,"%s") || !strcmp(label,"untagged"))){
                timeDraw(label,original.Get(),modelPS.Get());
                // The timing batch also drew the baseline. Restore both targets
                // before comparison so a missing candidate pixel cannot pass.
                ctx->UpdateSubresource(scene.tex.Get(),0,nullptr,pattern.data(),sw*4,0);
                ctx->ClearRenderTargetView(rt[1],clear);
            }
            ctx->Draw(4,0);""" % tuple(timing))
    replace("auto colors=copy(dest);", """
        return copy(dest);
        };
        bool transparent = expected==0;
        std::vector<Color> reference;
        if(!transparent) reference=render(false);
        auto colors=render(true);
        if(!transparent && reference!=colors)fail(std::string("pixel mismatch: ")+label);
        if(expected<0){ comparisons++;return; }
        ID3D11ShaderResourceView* sr[3]={scene.srv.Get(),ui.srv.Get(),scene.srv.Get()};""")
    replace("auto stock=copy(dest);", """
        auto stock=copy(dest);
        if(transparent){
            if(stock!=colors)fail(std::string("unexpected overlay: ")+label);
            ++blank;
        }""")
    start = source.index('    std::ifstream fresh("diag.bin"')
    end = source.index('    for(int i=0;i<6;', start)
    source = source[:start] + """
    auto fresh=readFile("candidate.bin"), reference=readFile("oracle.bin");
    const char* names[]={%s};
    int countsByCase[]={%s};
    if(fresh.size()!=std::size(names)*4096||reference.size()!=fresh.size())fail("bad case size");
    for(int i=0;i<std::size(names);++i){
        dataBin=srv(1024,fresh.data()+4096*i);
        oracleBin=srv(1024,reference.data()+4096*i);
        expected=countsByCase[i];
        run(names[i],home,true,expected!=0,0,0,true,false,true);
    }
    dataBin=bins;
    oracleBin=input;
    expected=0;
    uint32_t busy[4]={217u<<6,0,0,0};
    auto crowded=srv(4,busy);
    ctx->PSSetShaderResources(4,1,crowded.GetAddressOf());
    run("busy",home,true,false,0,0,true,false,true);
    ctx->PSSetShaderResources(4,1,counts.GetAddressOf());
    expected=4;
""" % (names, counts) + source[end:]
    replace('auto empty=srv(1024,bytes.data());', 'auto empty=srv(1024,bytes.data());dataBin=empty;')
    replace('run("wait",home,true,true', 'run("wait",home,true,false')
    replace('printf("checked %d', 'printf("transparent %d\\n",blank);printf("checked %d')
    replace('    run("nomap",', """
    expected=-1;
    for(int alpha:{255,37}){
        const float plain[]={.25f,.5f,.75f,float(alpha)/255};
        ctx->ClearRenderTargetView(untagged.rtv.Get(),plain);
        run(alpha==255?"untagged":"partial",home,true,false,0,0,false,false,true,0,true);
    }
    expected=4;
    run("nomap",""")
    if modern:
        shutil.copyfile(SRC / "blend.inl", OUT / "blend.inl")
        replace('makePS("packed-3516.cso",&modelPS)', 'makePS("fixture/ps3591.dxbc",&modelPS)')
        replace('makePS("original/packed-3516.cso",&original)', 'makePS("original/packed-3591.cso",&original)')
        replace('auto surface=[&](int w=W,int h=H){',
                'auto surface=[&](int w=W,int h=H,DXGI_FORMAT format=DXGI_FORMAT_R8G8B8A8_UNORM){')
        replace('d.Format=DXGI_FORMAT_R8G8B8A8_UNORM;', 'd.Format=format;')
        replace('    Surface untagged=surface(1,1);', '#include "blend.inl"\n    Surface untagged=surface(1,1);')
        start = source.index('        const float clear[]')
        end = source.index('        UINT stride=112', start)
        source = source[:start] + "        beginLayers();\n" + source[end:]
        start = source.index('                ctx->UpdateSubresource(scene.tex.Get()')
        end = source.index('            }\n            ctx->Draw(4,0);', start)
        source = source[:start] + """                beginLayers();
                ctx->PSSetShaderResources(13,1,ordinary?untagged.srv.GetAddressOf():actor.GetAddressOf());
""" + source[end:]
        replace('        ctx->RSSetViewports(1,&vp);D3D11_RECT entire',
                '        resolveLayers(candidate && (!strcmp(label,"marsh") || !strcmp(label,"direct")));\n'
                '        ctx->RSSetViewports(1,&vp);D3D11_RECT entire')
        replace('    original.Reset();', '    additiveMode=true;\n    original.Reset();')
        replace("if(!transparent && reference!=colors)", "if(!transparent && !expectDot && reference!=colors)")
        replace('        if(diag||outside||', """
        // Changed colors are intentional. Check the T4 footprint instead of
        // requiring equal RGB for a new typeface and translucent backing.
        if(!transparent && expectDot && !additiveMode){
            int mismatch=0;
            for(int j=0;j<W*H;j++)
                mismatch += (reference[j]!=stock[j]) != (colors[j]!=stock[j]);
            if(mismatch>8)fail(std::string("changed footprint ")+label+" "+std::to_string(mismatch));
        }
        if(additiveMode && expectDot){
            if(diag||outside||ink<expected*85||changed>expected*2500)fail("additive fallback");
        } else if(diag||outside||""")
    (OUT / "draw.cpp").write_text(source, encoding="utf-8")
    for name in ("build.cmd", "timing.inl", "device.inl"):
        shutil.copyfile((T3 if name == "build.cmd" else SRC) / name, OUT / name)
    subprocess.run(["cmd", "/c", "build.cmd"], check=True)
    labels = dict(zip(timing, ("town", "act1_4", "synthetic_8"), strict=True))
    labels["untagged"] = "untagged"
    return 119 + len(samples) - 15 + 3, sum(r.count == 0 for r in samples) + 2, {} if intel and not modern else labels


def main():
    global OUT
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--build-only", action="store_true")
    mode.add_argument("--intel", action="store_true", help="Run the pixel tests and T5 timing on Intel hardware in a separate directory")
    style = parser.add_mutually_exclusive_group()
    style.add_argument("--legacy", action="store_true", help="Replay the pre-contract T3 adapter in a separate directory")
    style.add_argument("--t4", action="store_true", help="Build the original opaque public-contract panel separately")
    args = parser.parse_args()
    if not __debug__:
        parser.error("T3's packer requires Python assertions")
    if args.legacy:
        OUT = OUT / "legacy"
    if args.t4:
        OUT = OUT / "t4"
    if args.intel:
        OUT = OUT / "intel"
    OUT.mkdir(exist_ok=True, parents=True)
    os.chdir(OUT)
    modern = not args.t4 and not args.legacy
    result = {"variants": compile_particles(args.legacy, modern), "shader_sha256": hashlib.sha256((OUT / PS).read_bytes()).hexdigest()}
    if args.intel and (OUT.parent / PS).is_file():
        if result["shader_sha256"] != hashlib.sha256((OUT.parent / PS).read_bytes()).hexdigest():
            raise ValueError("Intel replay shader differs from the primary particle build")
    if not args.build_only:
        expected, blank, labels = build_replay(args.legacy, args.intel, modern)
        if not args.legacy:
            for name in ("frames", "extra"):
                captured = (CAPTURES / (name + ".bin")).read_bytes()
                result[name + "_sha256"] = hashlib.sha256(captured).hexdigest()
                result[name + "_count"] = len(captured) // FRAME.size
        for h, flags in [(1080, []), (720, ["1", "scaled"])]:
            replay = subprocess.run([OUT / "draw.exe", *flags], stdout=subprocess.PIPE, encoding="utf-8")
            log = replay.stdout
            (OUT / f"draw-{h}.log").write_text(log, encoding="utf-8")
            replay.check_returncode()
            device = re.search(r"^adapter ([0-9a-f]+):([0-9a-f]+) (.+)$", log, re.MULTILINE)
            if not device or (args.intel and device[1] != "8086"):
                raise ValueError(f"Unexpected {h}p replay device")
            adapter = {"vendor": device[1], "device": device[2], "name": device[3]}
            if result.setdefault("adapter", adapter) != adapter:
                raise ValueError("D3D11 adapter changed between replays")
            if f"checked {expected} compositing cases" not in log or f"transparent {blank}" not in log:
                raise ValueError(f"Incomplete {h}p replay")
            times = {}
            for label, old, new in re.findall(r"timing (\w+) ([\d.]+) ([\d.]+)", log):
                times[labels[label]] = {"old": float(old), "new": float(new)}
            if len(times) != len(labels):
                raise ValueError(f"Missing {h}p timings")
            result[h] = {"checked_guides" if modern else "identical_t3": expected - blank,
                         "identical_stock": blank}
            if modern:
                probes = [line for line in log.splitlines() if line.startswith("panel ")]
                if len(probes) != 4:
                    raise ValueError("Missing backing transparency probes")
                result[h]["panel_samples"] = probes
                from PIL import Image
                for view in ("area1", "area6", "area59", "area80", "area102", "direct"):
                    path = OUT / (view + ("-720" if h == 720 else "") + ".rgba")
                    image = Image.frombytes("RGBA", (260, 156), path.read_bytes())
                    image.convert("RGB").save(path.with_suffix(".png"))
            if times:
                result[h]["median_us_per_draw"] = times
    report = json.dumps(result, indent=2)
    (OUT / ("build.json" if args.build_only else "report.json")).write_text(report + "\n", encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
