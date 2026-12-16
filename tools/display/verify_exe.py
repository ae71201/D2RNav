"""Compare a detached Windows EXE with a fresh native SDK build, including complete ZIPs."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT/"tools"), str(ROOT)]
import compiler
import desktop_common
import exporter
import nav
import nav_compute
import nav_graphics
import styles

WORK = ROOT/"artifacts"/("builder-check-" + nav.version())
EXE = WORK/"standalone"/"D2RNavBuilder.exe"


def profiles(mode):
    base = styles.defaults(mode)
    yield "default", base
    yield "rename", dict(base, labels={"20": "试炼之塔", "167": "小站"})
    for lang in ("enUS", "koKR"):
        profile = base.copy()
        desktop_common.switch_language(profile, lang)
        yield lang, profile
    custom = dict(base, labels={"20": "高塔入口", "6": "荒地"}, hidden=[94],
                  colors={"167": "#DA80FF"}, normal="#B5EEFF", background="#120E0B",
                  fontSize=20, backgroundAlpha=81, textAlpha=92, markerAlpha=88,
                  corners="round", arrowShape="triangle", markerShape="circle")
    if mode == "edge":
        custom.update(rangeX=94, rangeY=102, offsetX=12, offsetY=-6)
    else:
        custom.update(columns=3, gapX=10, gapY=8, x=480, y=base["y"]+15, scale=108)
    yield "custom", custom


def native(profile, out):
    mode = profile["mode"]
    base = styles.defaults(mode)
    if profile == base or profile["locale"] in ("enUS", "koKR") or profile == dict(base, labels=profile["labels"]):
        locale = None
        if profile != base:
            locale = out/"locale.json"
            names = styles.validate(profile)
            locale.write_text(json.dumps({i: s for i, s in enumerate(names) if s}), encoding="utf8")
        return nav_graphics.compile_graphics(mode, out, nav.CACHE, locale)
    # The SDK and EXE share typed profile -> HLSL generation, not compilation or packaging.
    source = out/"custom.hlsl"
    source.write_text(compiler.profile_source(profile), encoding="utf8")
    code = out/"custom.cso"
    result = subprocess.run([compiler.FXC, "/nologo", "/O3", "/T", "ps_5_0", "/E", "main",
                             "/Fo", code, source], cwd=out, capture_output=True, check=True)
    if result.stderr.strip():
        raise RuntimeError(result.stderr.decode(errors="replace"))
    stock = nav_graphics.Package(nav.CACHE/"WayfinderHD13"/nav_graphics.RESOLVE)
    return nav_graphics.package_pixel(stock, code.read_bytes(), out, mode)


def compare(case, profile, kernel, common):
    mode = profile["mode"]
    folder = WORK/case/mode
    folder.mkdir(exist_ok=True, parents=True)
    cfg = folder/"settings.json"
    cfg.write_bytes(desktop_common.profile_bytes(profile))
    output = folder/"export.zip"
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PYTHON", "WF_CACHE", "_PYI"))}
    env.update(PATH=os.pathsep.join([os.environ["SystemRoot"]+"\\System32",os.environ["SystemRoot"]]),
               D2RNAV_DISPLAY_WARP="1")
    subprocess.run([EXE, "--export", cfg, output], cwd=EXE.parent, env=env, timeout=240,
                   check=True, creationflags=subprocess.CREATE_NO_WINDOW)
    pixel = native(profile, folder)
    nav.write_mod(folder, mode, common, kernel, pixel)
    expected = folder/(nav.MODES[mode]+".zip")
    a, b = expected.read_bytes(), output.read_bytes()
    files, actual = [nav.read_zip(p, nav.prefix(mode)) for p in (expected, output)]
    diff = sorted(k for k in files.keys() | actual.keys() if files.get(k) != actual.get(k))
    ref = nav.PACKAGES/expected.name
    changes = sorted(k for k, v in nav.read_zip(ref, nav.prefix(mode)).items() if files.get(k) != v)
    if diff or len(files) != 129 or a != b or changes != ([] if case=="default" else [nav.PS]):
        raise ValueError((case, mode, diff, changes, nav.digest(a), nav.digest(b)))
    if case=="default" and a != ref.read_bytes():
        raise ValueError("Release mismatch")
    source = exporter.package(mode, compiler.compile_style(profile))
    if source != a:
        raise ValueError("Source mismatch")
    print(case, mode, nav.digest(a), flush=True)
    return dict(case=case, mode=mode, files=len(files), changed=changes,
                native=nav.digest(a), exe=nav.digest(b), source=nav.digest(source))


def main():
    EXE.parent.mkdir(exist_ok=True, parents=True)
    shutil.copyfile(ROOT/"developer"/EXE.name, EXE)
    common = nav.common_files()
    with ThreadPoolExecutor(max_workers=3) as pool:
        kernels = {k:pool.submit(nav_compute.compile_compute,k,WORK/k,nav.CACHE) for k in ("edge","panel")}
        jobs = [pool.submit(compare,case,profile,kernels["edge" if m=="edge" else "panel"].result(),common)
                for m in nav.MODES for case,profile in profiles(m)]
        rows = [job.result() for job in jobs]
    report = dict(version=nav.version(), builder=nav.digest(EXE.read_bytes()), checks=rows)
    (WORK/"hashes.json").write_text(json.dumps(report,indent=2)+"\n", encoding="utf8")
    print(f"{len(rows)} ZIPs, {sum(r['files'] for r in rows)} entries matched")


if __name__ == "__main__":
    main()
