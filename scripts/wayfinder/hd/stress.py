"""Exercise actual HD14 and HD15 graphics with an intermediate resampling pass."""

import argparse
from hashlib import sha256
import json
import os
import subprocess

from link import SRC, OUT


def compile_test():
    t = OUT / "timing"
    s = (t / "test.cpp").read_text(encoding="utf-8")

    def swap(old, new):
        nonlocal s
        if s.count(old) != 1:
            raise ValueError("Unexpected replay fixture near " + old[:64])
        s = s.replace(old, new)

    swap("bool scaled=argc==3;int sw=scaled?1280:W,sh=scaled?720:H;",
         "int sh=atoi(argv[1]),sw=sh*16/9;bool scaled=sw!=W;")
    start, end = s.index("    std::ofstream logTime"), s.index("    auto cases=readFile")
    s = s[:start] + '    auto measure=[](auto...){};\n' + s[end:]
    # Draw the two actual carrier shaders from identical bins. Bind the
    # corresponding intermediate texture for each release's resolve.
    swap("if(timed){", "if(true){")
    swap("for(int i=timed?0:1;i<2;i++)", "for(int i=0;i<2;i++)")
    swap("    auto run=[&]", '#include "rescale.inl"\n    auto run=[&]')
    swap('#include "replay.inl"', '#include "compare.inl"')
    for name in ("rescale.inl", "compare.inl"):
        (t / name).write_bytes((SRC / name).read_bytes())
    (t / "stress.cpp").write_text(s, encoding="utf-8")
    cmd = (t / "test.cmd").read_text().replace("test.", "stress.")
    (t / "stress.cmd").write_text(cmd)
    subprocess.run(["cmd", "/c", r"timing\stress.cmd"], cwd=OUT, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--intel", action="store_true")
    args = parser.parse_args()
    compile_test()
    env = dict(os.environ)
    env.pop("WF_INTEL", None)
    if args.intel:
        env["WF_INTEL"] = "1"
    report = {"shaders": {p.name: sha256(p.read_bytes()).hexdigest()
                          for p in sorted((OUT/"shaders").glob("*.bin"))},
              "model": "D3D11 clamped bilinear to 1920x1080 with subpixel offsets, no temporal history"}
    for h in (1080, 720, 540):
        out = subprocess.check_output([OUT/"timing/stress.exe", str(h)], cwd=OUT, text=True, env=env)
        print(out, flush=True)
        table = {}
        for line in out.splitlines():
            if line.startswith("GPU "):
                report["gpu"] = line[4:]
            if line.startswith("area "):
                _, level, total, old, new, mismatch, peak, fixed = line.split()
                table[level] = dict(cases=int(total), hd14_hidden=int(old), hd15_hidden=int(new),
                                    zero_phase_cases=int(total)//5, hd14_zero_phase_hidden=int(fixed),
                                    label_mismatch=int(mismatch), top_peak=int(peak))
        if set(map(int, table)) != {4, *range(75,84),100,101,102}:
            raise ValueError("Incomplete map test")
        report[str(h)] = table
    path = OUT / ("stress-intel.json" if args.intel else "stress.json")
    path.write_text(json.dumps(report, indent=2) + "\n")
    for h in (1080,720,540):
        for row in report[str(h)].values():
            if row["hd15_hidden"] or row["label_mismatch"]:
                raise ValueError(f"HD15 resample failure at {h}, see {path}")


if __name__ == "__main__":
    main()
