"""Offline HD graphics validation and paired GPU timings. No game files written."""

import argparse
import csv
import hashlib
import json
import os
import re
import shutil
import statistics
import struct
import subprocess

from link import HD, OUT, SRC, link
from dual.wire import encode


def fixture():
    data = (OUT.parent / "frames.bin").read_bytes() + (OUT.parent / "extra.bin").read_bytes()
    frames = list(struct.iter_unpack("<1024I", data))
    assert len(frames) == 204
    # Both releases consume the same unmodified 574601 captures.
    for level in (6, 59, 76, 80, 92, 102):
        for motion in (0x78, 0x8f, 0xf7, 0x11):
            frame = list(frames[level - 1])
            frame[229] = motion
            frames.append(frame)
    for offset, value in ((236, 0x4e415631), (236, 0x57460203), (239, 0), (239, 137),
                          (225, 0), (225, 0x200100), (244, 0), (217, 0)):
        frame = list(frames[5])
        frame[offset] = value
        frames.append(frame)
    # A full eight-slot transport stress case. The production table currently
    # defines up to six names. Only slots with defined labels should draw.
    frame = list(frames[79])
    frame[225] |= 0xff00
    frame[250:252] = [0, 1 + (3 << 16)]
    frames.append(frame)
    wire = b"".join(encode(r) for r in frames)
    assert len(wire) == 237 * 240
    (OUT / "wire.bin").write_bytes(wire)
    (OUT / "cases.bin").write_bytes(b"".join(struct.pack("<1024I", *r) for r in frames))


def build_test():
    # HD13 retained the HD12 fixture paths. Bind the HD13 release inputs.
    timing = OUT / "timing"
    timing.mkdir(exist_ok=True)
    for name in ("motion.txt", "replay.bin", "panel.sprite", "native.rgb", "blue.rgb",
                 "stockcompose1.dxbc", "carrierVS.cso", "edgeSamples.bin"):
        shutil.copyfile(HD / name, OUT / name)
    shutil.copyfile(SRC / "replay.inl", timing / "replay.inl")
    shutil.copyfile(HD / "timing/test.cmd", timing / "test.cmd")
    text = (HD / "timing/test.cpp").read_text(encoding="utf-8")

    def swap(old, new):
        nonlocal text
        if text.count(old) != 1:
            raise ValueError("HD12 fixture changed near " + old[:60])
        text = text.replace(old, new)

    text = text[:text.index("        auto doPS=")] + '#include "replay.inl"\n'
    text = text.replace('"mods/WayfinderHD12/WayfinderHD12.mpq/',
                        '"../../WayfinderHD13/mods/WayfinderHD13/WayfinderHD13.mpq/')
    text = text[:text.index("    auto bench=")] + text[text.index("    auto texture="):]
    swap("timing/vs.native", "../../WayfinderDual/hd/clean-fixture/vsresolve.dxbc")
    swap("timing/ps.native", "../../WayfinderDual/hd/clean-fixture/resolve0.dxbc")
    swap('../WayfinderHD9/clean-fixture/compose1.dxbc",&h3ps', '../../WayfinderDual/hd/clean-fixture/compose1.dxbc",&h3ps')
    swap('../WayfinderHD9/clean-fixture/compose1.dxbc",&noedge', 'full.dxbc",&noedge')
    # The tiny carrier draw needs a longer batch than the full-screen draws.
    swap('auto query=[&](D3D11_QUERY typ){', '''const int batch = !strcmp(label,"carrier") ? 64 : reps;
      auto query=[&](D3D11_QUERY typ){''')
    swap('j<reps;j++', 'j<batch;j++')
    swap('f.Frequency/reps', 'f.Frequency/batch')
    swap("    int variant=1,keep=15;", """
    auto cases=readFile("cases.bin"),wire=readFile("wire.bin");
    if(cases.size()!=237*4096||wire.size()!=237*240)fail("bad captures");
    auto oldScene=surface(W,H,DXGI_FORMAT_R16G16B16A16_FLOAT);
    int frame=0, packets=0, topPeak=0, topGreen=0;
    bool hasWire=false, busy=false;
    bool keepImage=false,timed=false,corrupt=false,checkPacket=true;
    ComPtr<ID3D11PixelShader> prevBill;
    makePS("../../WayfinderDual/hd/carrierPS.cso",&prevBill);
    """)
    swap("check(D3D11CreateDevice(nullptr,D3D_DRIVER_TYPE_HARDWARE", """
    bool intel=getenv("WF_INTEL")!=nullptr;
    ComPtr<IDXGIAdapter> requested;
    if(intel){
        ComPtr<IDXGIFactory> factory;
        check(CreateDXGIFactory(IID_PPV_ARGS(&factory)),"DXGIFactory");
        for(UINT k=0; ; ++k){
            check(factory->EnumAdapters(k,requested.ReleaseAndGetAddressOf()),"Intel adapter missing");
            DXGI_ADAPTER_DESC d{}; requested->GetDesc(&d); if(d.VendorId==0x8086)break;
        }
    }
    check(D3D11CreateDevice(requested.Get(),intel?D3D_DRIVER_TYPE_UNKNOWN:D3D_DRIVER_TYPE_HARDWARE""")
    swap('std::ofstream logTime(std::string("timing/")', 'std::ofstream logTime(std::string(intel?"timing/intel-":"timing/")')
    swap("ctx->Draw(4,0);\n        };", """
            if(timed){
                auto bind=[&](int i){
                    ctx->PSSetShader(i?modelPS.Get():prevBill.Get(),nullptr,0);
                };
                if(frame==5&&!strcmp(label,"native"))measure("carrier",2,bind,4);
                rt[0]=oldScene.rtv.Get();ctx->OMSetRenderTargets(2,rt,nullptr);
                ctx->ClearRenderTargetView(rt[0],emptyCol);
                ctx->ClearRenderTargetView(rt[1],whiteA);
                bind(0);ctx->Draw(4,0);
                rt[0]=scene.rtv.Get();ctx->OMSetRenderTargets(2,rt,nullptr);
                ctx->ClearRenderTargetView(rt[0],emptyCol);
                ctx->ClearRenderTargetView(rt[1],whiteA);
                bind(1);
            }
            ctx->Draw(4,0);
        };""")
    swap('auto doResolve=[&](int i){', '''auto doResolve=[&](int i){
         ctx->PSSetShaderResources(11,1,i?scene.srv.GetAddressOf():oldScene.srv.GetAddressOf());''')
    swap('for(int i=0;i<2;i++){doResolve(i);', 'for(int i=timed?0:1;i<2;i++){doResolve(i);')
    swap('measure("resolve",2,doResolve,4);',
         'if(timed && (frame==5&&!strcmp(label,"native")||frame==79))measure(frame==5?"resolve":"cityResolve",2,doResolve,4);')
    # No legacy masking of unrelated viewport regions. Flip one full CRC
    # cell after resolve to prove that compose rejects a damaged packet.
    text = text[:text.index('        if(!strcmp(label,"measured"))')] + """
        if(corrupt){
            UINT x=UINT((528+4*6)*sw/W),end=UINT((528+5*6)*sw/W);
            D3D11_BOX box{x,0,0,end,1,1};
            Color bad=wire[frame*240+4]?Color{1,0,140,0}:Color{140,0,1,0};
            Color bytes[6]={bad,bad,bad,bad,bad,bad};
            for(UINT k=x;k<end;++k)bytes[k-x][1]=pattern[k][1];
            ctx->UpdateSubresource(resolved.tex.Get(),0,&box,bytes,sizeof(bytes),0);
        }
    """ + text[text.index("        ctx->RSSetViewports(1,&vp);", text.index('        if(!strcmp(label,"measured"))')):]
    (timing / "test.cpp").write_text(text, encoding="utf-8")
    cmd = timing / "test.cmd"
    cmd.write_text(cmd.read_text().replace("d3d11.lib", "dxgi.lib d3d11.lib"))
    subprocess.run(["cmd", "/c", r"timing\test.cmd"], cwd=OUT, check=True)


def replay(intel=False):
    fixture()
    build_test()
    prefix = 'intel-' if intel else ''
    env = dict(os.environ)
    env.pop('WF_INTEL', None)
    if intel:
        env['WF_INTEL'] = '1'
    report = {"shaders": {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                          for p in sorted((OUT / "shaders").glob("*.bin"))},
              "inputs": {p: hashlib.sha256((OUT.parent / p).read_bytes()).hexdigest()
                         for p in ("frames.bin", "extra.bin")}}
    for height, args in ((1080, []), (720, ["scaled"])):
        output = subprocess.check_output([OUT / "timing/test.exe", "8", *args], cwd=OUT, text=True, env=env)
        print(output, flush=True)
        (OUT / f"{prefix}replay-{height}.log").write_text(output, encoding="utf-8")
        assert "Validated 296" in output
        frames, packets, peak, green = map(int, re.search(
            r"Passed (\d+) frames, (\d+) packets, peak (\d+), green (\d+)", output).groups())
        assert frames == (389 if intel else 401) and packets == 356 and green == 0
        report[height] = {"gpu": re.search(r"GPU (.*)", output)[1], "frames": frames,
                          "packets": packets, "top_red_blue_peak": peak, "green_changed": green}
        if intel:
            continue
        rows = {}
        with (OUT / f"timing/{height}-8.csv").open() as f:
            for label, old, new in csv.reader(f):
                rows.setdefault(label, []).append((float(old), float(new)))
        assert set(rows) == {"carrier", "resolve", "cityResolve", "native", "closed", "corner", "city"}
        times = {}
        for label, pairs in rows.items():
            assert len(pairs) >= 120
            old, new = map(statistics.median, zip(*pairs))
            paired = statistics.median(100*(b/a-1) for a, b in pairs)
            bands = [statistics.quantiles(series, n=10) for series in zip(*pairs)]
            times[label] = {"hd14_us": round(old, 4), "hd15_us": round(new, 4),
                            "change_pct": round(100*(new/old-1), 2), "pairs": len(pairs),
                            "paired_change_pct": round(paired, 2),
                            "p10_p90_us": [[round(q[0], 3), round(q[-1], 3)] for q in bands]}
        report[height]["timing"] = times
    print(json.dumps(report, indent=2))
    (OUT / f"{prefix}report.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay-only", action="store_true")
    if not __debug__:
        parser.error("Run with Python assertions enabled")
    parser.add_argument("--intel", action="store_true", help="Test the Intel adapter, without timestamps")
    args = parser.parse_args()
    if not args.replay_only:
        link()
    replay(args.intel)
