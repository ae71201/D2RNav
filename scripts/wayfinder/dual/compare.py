"""Paired native-resolution D3D11 GPU replay. Run after both graphics suites."""
from hashlib import sha256
import json
import os
from pathlib import Path
import statistics as st
import subprocess
import sys

SRC = Path(__file__).resolve().parent
ROOT = SRC.parents[2]
sys.path.insert(0,str(ROOT))
from scripts.wayfinder.compat.pso.check import Package
BASE = ROOT / "artifacts/WayfinderDual2"
HD = BASE / "hd"
OUT = BASE / "compare"


def build(control_only=False):
    OUT.mkdir(exist_ok=True)
    for name in ("vs_transparent_resolve.bin","ps_transparent_resolve.bin"):
        raw=Package(BASE.parent/"WayfinderHD13"/name)[0].code
        (OUT/(name+".cso")).write_bytes(raw)
    for product, checks in {
        "D2RNavP":[("ps_popcorn_uber_billboard_p.bin",3591,"particle/fixture/ps3591.dxbc")],
        "D2RNavM":[("ps_popcorn_uber_billboard_p.bin",3591,"hd/carrierPS.cso"),
                          ("vs_transparent_resolve.bin",0,"hd/clean-fixture/vsresolve.dxbc"),
                          ("ps_transparent_resolve.bin",0,"hd/clean-fixture/resolve0.dxbc"),
                          ("ps_compose_p.bin",1,"hd/clean-fixture/compose1.dxbc")],
    }.items():
        manifest=json.loads((BASE/"manifests"/(product+".json")).read_bytes())
        for file,i,path in checks:
            key="data/hd/shaders/"+file
            blob=Package(BASE/"mods"/product/(product+".mpq")/key)
            if sha256(blob.raw).hexdigest()!=manifest[key] or blob[i].code!=(BASE/path).read_bytes():
                raise ValueError("unverified graphics input "+path)
    s=(HD/"timing/dimensions.cpp").read_text(encoding="utf-8")
    def block(first,last):
        start=s.index(first)
        return s[start:s.index(last,start)]
    blend=(SRC.parent/"particle/blend.inl").read_text(encoding="utf-8")
    code=(SRC/"compare.inl").read_text(encoding="utf-8")
    for key,part in [
        ("blend",blend[blend.index("D3D11_BLEND_DESC blendDesc"):blend.index("D3D11_SAMPLER_DESC pointDesc")]),
        ("quad",block("            for(int j=0;j<4;j++){","            ctx->UpdateSubresource(vb.")),
        ("camera",block("        camera[6]=", "        D3D11_VIEWPORT viewportScaled")),
        ("map",block("        std::vector<Color> m(W*H","        D3D11_RECT visible")),
    ]:
        code=code.replace("@"+key+"@",part)
    (OUT/"compare.cpp").write_text(s[:s.index("    auto h3surf=")]+code,encoding="utf-8")
    # Isolate HD's tile rejection using the matching full-layout build.
    control=(s[:s.index("    auto h3surf=")]+code).replace('makePS("clean-fixture/compose1.dxbc",&composePS)',
        'makePS("full.dxbc",&composePS)').replace('int batch=intel?1:(H>=2160?5:12);','int batch=1;')
    control=control.replace('int samples=intel?30:60;', 'int samples=18;').replace('j=-12','j=-6')
    control=control.replace('for(auto [level,name,mapOn,capturedCenter]:runs){',
        'for(auto [level,name,mapOn,capturedCenter]:runs){ if(!mapOn||!capturedCenter)continue;')
    (OUT/"control.cpp").write_text(control,encoding="utf-8")
    cmd=(HD/"timing/dimensions.cmd").read_text().replace("timing\\dimensions.", "compare.")
    if control_only:
        cmd=cmd.replace("compare.", "control.")
    (OUT/"compare.cmd").write_text(cmd)
    subprocess.run(["cmd","/c","compare.cmd"],cwd=OUT,check=True)


def bench(adapter,w,h,control=False):
    env=dict(os.environ)
    env.pop("WF_INTEL",None)
    if adapter=="intel":
        env["WF_INTEL"]="1"
    p=subprocess.run([OUT/("control.exe" if control else "compare.exe"),str(w),str(h),str(w),str(h)],env=env,cwd=HD,
                     stdout=subprocess.PIPE,text=True,timeout=120)
    (OUT/(("control-" if control else "")+f"{adapter}-{h}.log")).write_text(p.stdout)
    if p.returncode:
        print(p.stdout[-350:])
        p.check_returncode()
    rows={}
    for line in p.stdout.splitlines():
        if line.startswith("GPU "):
            print(line,w,h,flush=True)
        if line.startswith("sample "):
            _,key,*values=line.split()
            rows.setdefault(key,[]).append(tuple(map(float,values)))
    if len(rows)!=(2 if control else 4):raise ValueError("missing view")
    result={}
    for key,values in rows.items():
        if len(values)<15: raise ValueError("insufficient timestamps")
        diff=[b-a for _,a,b in values]
        fields=[*zip(*values),[a-z for z,a,b in values],[b-z for z,a,b in values],diff]
        stats={k:round(st.median(v),3) for k,v in zip(
            ("stock","T5","HD15","T5_extra","HD15_extra","HD15_minus_T5"),fields)}
        q=st.quantiles(diff,n=10,method="inclusive")
        result[key]=dict(stats,n=len(values),p10=round(q[0],3),p90=round(q[-1],3))
        print(key,result[key],flush=True)
    return result


if __name__=="__main__":
    control="--control" in sys.argv
    build(control)
    report={"units":"us","delivery":json.loads((BASE/"manifests/delivery.json").read_bytes())}
    for dev in (("intel",) if control else ("nvidia","intel")):
        report[dev]={}
        for w,h in [(1920,1080),(2560,1440),(3840,2160),(1280,720)]:
            report[dev][h]=bench(dev,w,h,control)
            (OUT/("control.json" if control else "report.json")).write_text(json.dumps(report,indent=2)+"\n")
