"""Variable-size hardware replay of the packaged HD15 render stages."""

import argparse
from hashlib import sha256
import json
import os
import subprocess
from pathlib import Path

from link import OUT, SRC

DEST = OUT / "resolutions"
NATIVE = [
    (1280,720), (1920,1080), (2560,1440), (3840,2160), (2048,1080),
    (1366,768), (1600,900), (1920,1200), (1280,800), (1280,1024),
    (2560,1080), (3440,1440), (3840,1080), (1152,648), (1024,576),
    (960,540), (854,480), (800,450), (640,360), (512,288),
    (1024,640), (800,600), (640,480), (1237,697), (999,561),
    (853,479), (777,437), (481,271), (480,270), (426,240),
    (5120,1440), (1024,768), (1137,639), (768,432), (320,180), (1600,1200),
]
SCALED = [
    (1920,1080,1280,720), (1920,1080,1152,648), (1920,1080,960,540),
    (1920,1080,1024,576), (1920,1080,853,479), (1920,1080,640,360),
    (1920,1080,480,270), (1280,720,960,540), (1280,720,640,360),
    (2560,1440,1707,960), (2560,1440,1280,720), (2560,1440,854,480),
    (3840,2160,2560,1440), (3840,2160,1920,1080), (3840,2160,1280,720),
    (3840,2160,960,540), (3440,1440,1720,720), (1237,697,791,445),
    (1280,720,1920,1080), (1920,1080,2560,1440), (1920,1080,3840,2160),
    (1920,1080,426,240), (1920,1080,768,432), (3840,2160,1280,720+1)
]
CASES = [(w,h,w,h) for w,h in NATIVE] + SCALED


def compile_test():
    t = OUT / "timing"
    s = (t / "test.cpp").read_text(encoding="utf-8")

    def swap(old, new):
        nonlocal s
        if s.count(old) != 1:
            raise ValueError("Unexpected replay near " + old[:60])
        s = s.replace(old, new)

    def block(a,b,body):
        nonlocal s
        lo = s.index(a)
        s = s[:lo] + body + s[s.index(b,lo):]

    swap("constexpr int W=1920,H=1080;", "int W,H,sw,sh,P,Q;")
    swap("int main(int argc,char** argv){", """int main(int argc,char** argv){
        if(argc!=5)fail("expected W H sw sh");
        W=atoi(argv[1]);H=atoi(argv[2]);sw=atoi(argv[3]);sh=atoi(argv[4]);
        P=std::max(W,sw);Q=std::max(H,sh);""")
    block("    int count=0;", "    ComPtr<ID3D11VertexShader> modelVS", "")
    swap("bool scaled=argc==3;int sw=scaled?1280:W,sh=scaled?720:H;", "")
    swap("scene=surface(W,H,", "scene=surface(P,Q,")
    swap("normal=surface();","normal=surface(P,Q);")
    swap("black=surface();","black=surface(P,Q);")
    swap("padded=surface();","padded=surface(P,Q);")
    swap("float(sw)/W;transform[13]=float(sh)/H", "float(sw)/P;transform[13]=float(sh)/Q")
    swap("int xx=x*W/sw,yy=y*H/sh;","int xx=x*1920/sw,yy=y*1080/sh;")
    swap("3*(yy*W+xx)","3*(yy*1920+xx)")
    swap("float px=20.f;", "float px=20.f*H/1080.f;")
    swap("D3D11_RECT entire{0,0,W,H}", "D3D11_RECT entire{0,0,P,Q}")
    block("    std::ofstream logTime", "    auto cases=readFile", "    auto measure=[](auto...){};\n")
    block('    auto oldScene=', '    auto run=[&]', """
    int frame=0;
    auto col=[](int i){return i<120?i+72:i<192?i-120:i+48;};
    sd.Width=P;sd.Height=1;
    ComPtr<ID3D11Texture2D> lineBuffer;
    check(dev->CreateTexture2D(&sd,nullptr,&lineBuffer),"line staging");
#include "rescale.inl"
""")
    block("            if(timed){","        if(!points.empty())","            ctx->Draw(4,0);\n        };\n")
    block("        auto doResolve=","        ctx->OMSetBlendState(nullptr","        ctx->Draw(4,0);\n")
    block("        if(corrupt){","ctx->RSSetViewports(1,&vp);","        ")
    block("const int ax=capturedCenter?", "        ctx->IASetPrimitiveTopology", """
        float k=(capturedCenter?1.f:.5f)*H/1080.f;
        float ax=(capturedCenter?.5f:multiple?1.f/6:5.f/6)*W+2*k;
        float ay=capturedCenter?.5f*H-8*k:H/6.f-2*k;
        if(mapOn)for(int y=std::max(0,int(ay-12*k-1));y<std::min(H,int(ay+12*k+2));++y)
        for(int x=std::max(0,int(ax-19*k-1));x<std::min(W,int(ax+19*k+2));++x){
            int sx=int(floor(34.+2.*(x+.5-ax)/k)),sy=int(floor(18.+2.*(y+.5-ay)/k));
            if(sx<0||sx>=68||sy<0||sy>=36)continue;
            auto q=(const uint8_t*)atlas.data()+40+4*(sy*560+sx);
            float opacity=.55f*q[3]/255;
            m[y*W+x]=Color{uint8_t(q[0]*opacity),uint8_t(q[1]*opacity),uint8_t(q[2]*opacity),uint8_t(255-255*opacity)};
        }
        D3D11_RECT visible{0,0,W,H};ctx->RSSetScissorRects(1,&visible);
""")
    swap('#include "replay.inl"', '#include "dimensions.inl"')
    for name in ("rescale.inl","dimensions.inl"):
        (t/name).write_bytes((SRC/name).read_bytes())
    (t/"dimensions.cpp").write_text(s,encoding="utf-8")
    (t/"dimensions.cmd").write_text((t/"test.cmd").read_text().replace("test.", "dimensions."))
    subprocess.run(["cmd","/c",r"timing\dimensions.cmd"],cwd=OUT,check=True)


def run(intel, cases, name):
    env = dict(os.environ)
    env.pop("WF_INTEL",None)
    if intel:
        env["WF_INTEL"]="1"
    report = {"shaders": {p.name: sha256(p.read_bytes()).hexdigest()
                          for p in sorted((OUT/"shaders").glob("*.bin"))},
              "scope":"Full frame scene, D3D11 bilinear scaling, HD15 atlas at 55% opacity, height-based marker scale, no temporal reconstruction",
              "cases":[]}
    for size in cases:
        log = subprocess.check_output([OUT/"timing/dimensions.exe", *map(str,size)],cwd=OUT,env=env,text=True)
        checks=[]
        for line in log.splitlines():
            if line.startswith("GPU "):
                report["gpu"]=line[4:]
            if not line.startswith("case "):
                continue
            _,lv,layout,expected,pre,post,ink,ref,delta,leak=line.split()
            checks.append(dict(level=int(lv),layout=layout,expected=bool(int(expected)),before=int(pre),
                               after=int(post),ink=int(ink),reference=int(ref),diff=int(delta),edge=int(leak)))
        if len(checks)!=13:
            raise ValueError(log)
        a=sum(c["expected"] and c["layout"]=="center" and c["ink"]>0 for c in checks)
        b=sum(c["layout"] in ("left","right") and c["ink"]>0 for c in checks)
        row=dict(size=size,center=a,corner=b,wrong=sum(c["diff"]>0 for c in checks),
                 data=sum(c["before"]>0 or c["after"]>0 for c in checks),
                 leaks=max(c["edge"] for c in checks),
                 silent=all(not c["ink"] for c in checks if not c["expected"]),checks=checks)
        report["cases"].append(row)
        print(*size, "center",a,"corner",b,"mismatch",row["wrong"],"packet",row["data"],"edge",row["leaks"],flush=True)
        (DEST/name).write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--intel",action="store_true")
    parser.add_argument("--quick",action="store_true")
    parser.add_argument("--skip-build",action="store_true")
    args=parser.parse_args()
    DEST.mkdir(parents=True,exist_ok=True)
    if not args.skip_build:
        compile_test()
    run(args.intel, [CASES[i] for i in (0,1,2,3,15,17,23,36,54)] if args.quick else CASES,
        ("quick-" if args.quick else "")+("intel.json" if args.intel else "nvidia.json"))
