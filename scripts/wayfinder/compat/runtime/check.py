"""D3D12 runtime comparison for compute shaders retaining the HD13 contract."""

import argparse
from collections import Counter
import csv
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import statistics
import struct
import subprocess
import sys

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[3] / "artifacts/WayfinderCompat/runtime"
CORE = HERE.parents[1] / "core"
sys.dont_write_bytecode = True
sys.path[:0] = [str(CORE / "bench"), str(CORE / "tests")]
import run as bench
import fixtures

# Only use the existing generators. Redirect every simulator scratch path.
bench.OUT = fixtures.OUT = OUT
VENDORS = {"nvidia": "0x10de", "intel": "0x8086", "amd": "0x1002"}
HD13 = "28e0aeb2cb0d22b0719d1ea3211a5b367b0d4c4c7e7fadc6c2aae55474bebb0c"
WORDS = struct.Struct("<40I")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def build():
    source = HERE / "replay.cpp"
    staged = OUT / "replay.cpp"
    program = OUT / "replay.exe"
    if program.exists() and staged.exists() and source.read_bytes() == staged.read_bytes():
        return program
    vc = next(Path("C:/Program Files/Microsoft Visual Studio").glob("*/Community/VC/Auxiliary/Build/vcvars64.bat"))
    shutil.copyfile(source, staged)
    (OUT / "build.cmd").write_text(
        f'@call "{vc}" >nul\n'
        '@cl /nologo /utf-8 /O2 /EHsc /std:c++20 replay.cpp /Fe:replay.exe /link d3d12.lib dxgi.lib\n',
        encoding="mbcs")
    subprocess.run(["cmd", "/c", "build.cmd"], cwd=OUT, check=True)
    return program


def inputs(args):
    # Load the historical room lookup before bench redirects town_compare.D.
    frames = []
    if args.coverage in ("full", "quick"):
        frames.extend(fixtures.frames(args.coverage == "quick"))
    if args.variants:
        from variants import variants
        frames.extend(variants())
    records = list(bench.cases(args.warm, args.rounds))
    for n, frame in enumerate(frames):
        flag, _, payload = frame.line.strip().split(maxsplit=2)
        # A small light grid for accuracy only. Preserve chronological cache state.
        row = f"0 1 1 {n % 2} {int(flag != '-1')} 1 0 {payload}"
        records.append(("check:" + frame.group, n, frame.seed, frame.level, row))
    return records, frames


def unpack(line, paired):
    values = line.split()
    if len(values) != 43 * (2 if paired else 1):
        raise ValueError(f"unexpected row: {line[:200]}")
    stages = {}
    for i in range(0, len(values), 43):
        stages[int(values[i])] = (float(values[i+1]), float(values[i+2]),
                                  (0,) * 216 + tuple(map(int, values[i+3:i+43])))
    return stages


def projected(words):
    # Only compare valid published values. After a miss, a cleared signature
    # is authoritative even if the physical cache still contains old coordinates.
    seed = (words[217] if words[216] == 0x54334d31 and words[218] == (words[217] ^ 0xffffffff)
            else None)
    ok = words[236] == 0x4e415631
    return {
        "seed": seed,
        "level": words[239] if ok else None,
        "act": words[219] if ok else None,
        "frame_seed": words[238] if ok else None,
        "bounds": (words[240] & 65535, words[240] >> 16, words[241] & 65535, words[241] >> 16) if ok else (),
        "player": (words[227], words[242], words[243]) if ok else (),
        "display": words[228:230] if ok else (),
        "pins": words[244:248] if ok else (),
        "cache_hit": bool(words[225] & 4096) if ok else False,
    }


def summary(pairs, paired):
    groups = {}
    for label, _, _, _, _, _, _ in pairs:
        groups.setdefault(label, [])
    for row in pairs:
        groups[row[0]].append(row)
    for prefix in ("cold", "hit", "swap"):
        groups[prefix + "_all"] = [p for p in pairs if p[0].startswith(prefix + "_")]
    stats = {}
    for label, rows in groups.items():
        record = {"n": len(rows)}
        for column, name in ((-2, "hd13"), (-1, "test")):
            if column == -2 and not paired:
                continue
            samples = sorted(row[column] for row in rows)
            if not samples or min(samples) <= 0:
                raise ValueError(f"invalid timing samples for {label}")
            record[name + "_us"] = round(statistics.median(samples), 3)
            record[name + "_p95_us"] = round(samples[math.ceil(.95 * len(samples))-1], 3)
        if paired:
            record["paired_delta_pct"] = round(100 * (statistics.median(r[-1]/r[-2] for r in rows) - 1), 2)
        stats[label] = record
    return stats


def measure(args):
    OUT.mkdir(parents=True, exist_ok=True)
    program = build()
    data = args.shader.read_bytes()
    shader_id = digest(data)
    if digest(bench.BASE.read_bytes()) != HD13:
        raise ValueError("HD13 baseline changed")
    reference = shader_id == HD13 and args.adapter == "nvidia"
    paired = args.adapter == "nvidia" and not reference
    rows, frames = inputs(args)
    controls = list(bench.lighting())
    payload = ("\n".join(controls + [r[-1] for r in rows]) + "\n").encode("ascii")
    key = digest(bytes.fromhex(HD13) + (HERE / "replay.cpp").read_bytes() + payload)
    ref = OUT / f"reference-{key}.bin"
    if not reference and not paired and not ref.exists():
        raise ValueError("Run the same options with --adapter nvidia and no --shader to capture the reference first")
    old = list(WORDS.iter_unpack(ref.read_bytes())) if not reference and not paired else None
    if old is not None and len(old) != len(rows):
        raise ValueError("incomplete reference")

    def stage(content):
        dest = OUT / (digest(content) + ".dxil")
        if not dest.exists() or dest.read_bytes() != content:
            dest.write_bytes(content)
        return dest.name

    name = args.tag or ("hd13" if shader_id == HD13 else shader_id[:12])
    out = OUT / (args.adapter + "-" + name)
    out.mkdir(exist_ok=True)
    command = [program, stage(bench.STOCK.read_bytes()), stage(bench.BASE.read_bytes()) if paired else "-",
               stage(data), VENDORS[args.adapter]]
    print("Input", key, "frames", len(rows), "controls", len(controls), "paired", paired, flush=True)
    result = subprocess.run(command, cwd=OUT, input=payload, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            timeout=args.timeout)
    (out / "stderr.txt").write_bytes(result.stderr)
    if result.returncode:
        raise RuntimeError(f"runtime failure {result.returncode}: {result.stderr.decode('utf8', 'replace')[-1000:]}")
    gpu, *lines = result.stdout.decode("utf8").splitlines()
    for line, control in zip(lines, controls):
        mark, total, peak, cells = line.split()
        ordinary = int(control.split()[6])
        if mark != "light" or bool(int(total)) != bool(ordinary) or (ordinary >= 216 and int(peak) != ordinary):
            raise ValueError(f"native light control failed: {control} {line}")
    pairs, errors, captured = [], [], bytearray()
    differing = Counter()
    by_group = Counter()
    for j, ((group, ix, seed, level, _), line) in enumerate(zip(rows, lines[len(controls):], strict=True)):
        stages = unpack(line, paired)
        words = stages[2][2]
        baseline = stages[1][2] if paired else (0,)*216 + old[j] if old is not None else words
        expected = projected(baseline)
        actual = projected(words)
        captured.extend(WORDS.pack(*baseline[216:]))
        mismatch = {k: (expected[k], actual[k]) for k in expected if expected[k] != actual[k]}
        for k, value in (("seed", seed), ("level", level)):
            if actual[k] != value:
                mismatch["oracle_" + k] = (value, actual[k])
        if level is not None:
            act = 1 + sum(level >= i for i in bench.TOWNS[1:])
            if actual["act"] != act or actual["frame_seed"] != seed or not any(actual["pins"]):
                mismatch["publication"] = ((act, seed), (actual["act"], actual["frame_seed"]))
        if group.startswith("check:"):
            bounds = frames[ix].bounds
            if bounds and actual["bounds"] != bounds:
                mismatch["oracle_bounds"] = (bounds, actual["bounds"])
        elif ix >= 0:
            # For a hit, the first dispatch is warm-up and the next eight are averaged.
            which = int(group.startswith("hit_"))
            a = stages[1][which] if paired else None
            pairs.append((group, ix, seed, level, int(line[0]), a, stages[2][which]))
        if mismatch:
            errors.append([j, group, ix, mismatch])
            differing.update(mismatch.keys())
            by_group[group] += 1

    if not errors and (reference or paired):
        ref.write_bytes(captured)
    report = dict(gpu=gpu, shader_sha256=shader_id, hd13_sha256=HD13, input_key=key, paired=paired,
                  rounds=args.rounds, warm=args.warm, benchmark_grid=[30, 17], ordinary_lights=16,
                  checks=len(rows), accuracy_only=len(frames), native_light_controls=len(controls),
                  failures=len(errors), differing_fields=differing, failures_by_group=by_group,
                  examples=errors[:12], summary=summary(pairs, paired))
    with (out / "samples.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(("scene", "round", "seed", "level", "first", "hd13_us", "test_us"))
        writer.writerows(pairs)
    (out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(gpu, "failures", len(errors), "of", len(rows), "report", out / "report.json")
    for key in ("cold_all", "hit_all", "swap_all", "cold_A3", "walk_6", "enter_80"):
        print(key, report["summary"][key])
    if errors:
        print(errors[:2])
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shader", type=Path, default=bench.BASE)
    parser.add_argument("--adapter", choices=VENDORS, default="nvidia")
    parser.add_argument("--tag")
    parser.add_argument("--coverage", choices=("none", "quick", "full"), default="quick")
    parser.add_argument("--variants", action="store_true")
    parser.add_argument("--rounds", type=int, default=24)
    parser.add_argument("--warm", type=int, default=3)
    parser.add_argument("--timeout", type=int, default=600)
    options = parser.parse_args()
    if options.rounds < 1 or options.warm < 0 or (options.tag and not re.fullmatch(r"[a-zA-Z0-9_-]+", options.tag)):
        parser.error("invalid rounds, warm-up or tag")
    measure(options)
