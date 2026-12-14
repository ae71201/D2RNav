"""Offline comparison of two frozen 128-worker compute shaders using the eight-target contract."""

import argparse
from collections import Counter
import csv
import json
import subprocess

import check
from check import OUT, WORDS, bench, digest, fixtures
import test as contract  # scripts/wayfinder/core/tests/test.py, pure field conversions only

SHADERS = OUT.parent / "core128"
WORK = OUT / "core128"
bench.OUT = fixtures.OUT = WORK


def prepare(args):
    WORK.mkdir(parents=True, exist_ok=True)
    controls = list(bench.lighting())
    rows, detail = check.inputs(args)
    payload = ("\n".join(controls + [r[-1] for r in rows]) + "\n").encode("ascii")
    key = digest(bytes.fromhex(check.HD13) + (check.HERE / "replay.cpp").read_bytes() + payload)
    hd13 = OUT / f"reference-{key}.bin"
    if not hd13.is_file():
        raise ValueError("Run check.py on NVIDIA with the same coverage and timing options first")
    captures = WORDS.iter_unpack(hd13.read_bytes())
    scenes = contract.catalog()[1]
    maps = fixtures.read(fixtures.MAPS / "all.json") | fixtures.read(fixtures.HD / "holdout.json")
    oracle = []
    for row, values in zip(rows, captures, strict=True):
        label, ix, seed, area, _ = row
        f = detail[ix] if label.startswith("check:") else fixtures.Frame(label, "", seed, area)
        # HD13 has four compacted pins. Expand through W3.1 rules to eight
        # independent coordinates, validity/approximation bits and both ID words.
        oracle.append(contract.expected(f, (0,) * 216 + values, scenes, maps))
    print("HD13 oracle", key, len(oracle), "states", dict(Counter(r["status"] & 3 for r in oracle)),
          "levels", len({r["scene"] for r in oracle if r["scene"]}), flush=True)
    return rows, controls, payload, key, oracle


def compare(args):
    rows, controls, payload, key, oracle = prepare(args)
    if args.prepare_only:
        return
    control = args.against
    paired = args.adapter == "nvidia" or control != "original"
    if control == args.variant:
        raise ValueError("Choose two distinct kernels")
    variant = args.variant
    shaders = {name: (SHADERS / name / "combined.dxil").read_bytes()
               for name in (control, variant)}
    shaders["stock"] = bench.STOCK.read_bytes()
    hashes = {name: digest(data) for name, data in shaders.items()}
    reference = WORK / f"{control}-{hashes[control]}-{key}.bin"
    if not paired:
        if not reference.is_file():
            raise ValueError("First capture the original 128-worker shader with --adapter nvidia")
        saved = list(WORDS.iter_unpack(reference.read_bytes()))
        if len(saved) != len(rows):
            raise ValueError("Incomplete original 128-worker capture")

    def stage(name):
        path = WORK / (hashes[name] + ".dxil")
        if not path.exists() or digest(path.read_bytes()) != hashes[name]:
            path.write_bytes(shaders[name])
        return path.name

    suffix = args.coverage + ("-variants" if args.variants else "")
    if variant != "portable":
        suffix += "-" + variant
    if control != "original":
        suffix += "-vs-" + control
    directory = WORK / f"{args.adapter}-{suffix}"
    directory.mkdir(exist_ok=True)
    command = [check.build(), stage("stock"), stage(control) if paired else "-",
               stage(variant), check.VENDORS[args.adapter]]
    result = subprocess.run(command, cwd=WORK, input=payload, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, timeout=args.timeout)
    (directory / "stderr.txt").write_bytes(result.stderr)
    if result.returncode:
        raise RuntimeError(f"GPU replay failed ({result.returncode}): {result.stderr[-1000:]!r}")
    gpu, *lines = result.stdout.decode("utf8").splitlines()
    for line, light_case in zip(lines, controls):
        mark, total, peak, _ = line.split()
        ordinary = int(light_case.split()[6])
        if mark != "light" or bool(int(total)) != bool(ordinary) or (ordinary >= 216 and int(peak) != ordinary):
            raise ValueError(f"native light control failed: {light_case} {line}")
    pairs, errors, fields, groups = [], [], Counter(), Counter()
    captures = {control: bytearray(), variant: bytearray()}
    for n, (row, expected, line) in enumerate(zip(rows, oracle, lines[len(controls):], strict=True)):
        label, ix, seed, area, _ = row
        stages = check.unpack(line, paired)
        old = stages[1][2] if paired else (0,) * 216 + saved[n]
        new = stages[2][2]
        captures[control].extend(WORDS.pack(*old[216:]))
        captures[variant].extend(WORDS.pack(*new[216:]))
        baseline = contract.exported(old)
        candidate = contract.exported(new)
        diff = {}
        for name, target, actual in ((control, expected, baseline), (variant, expected, candidate),
                                     ("pair", baseline, candidate)):
            for field, val in target.items():
                if actual[field] != val:
                    diff[f"{name}.{field}"] = (val, actual[field])
        if diff:
            fields.update(diff.keys())
            groups[label] += 1
            errors.append([n, label, ix, diff])
        if not label.startswith("check:") and ix >= 0:
            which = int(label.startswith("hit_"))
            a = stages[1][which] if paired else None
            pairs.append((label, ix, seed, area, int(line[0]), a, stages[2][which]))
    if paired and not any(k.startswith(control+".") for k in fields):
        reference.write_bytes(captures[control])
    (directory / (variant + ".bin")).write_bytes(captures[variant])
    stats = {group: {k.replace("hd13_", control+"_").replace("test_", variant + "_"): v
                     for k, v in values.items()}
             for group, values in check.summary(pairs, paired).items()}
    if paired and any(control + "_us" not in row for row in stats.values()):
        raise RuntimeError("Missing paired reference time")
    report = dict(gpu=gpu, sha256=hashes, hd13_reference_key=key, paired=paired, rounds=args.rounds,
                  warm=args.warm, benchmark_grid=[30, 17], ordinary_lights=16, checks=len(rows),
                  native_light_controls=len(controls), failures=len(errors), differing_fields=fields,
                  failures_by_group=groups, examples=errors[:12], summary=stats)
    with (directory / "samples.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(("scene", "round", "seed", "level", "first", control+"_us", variant+"_us"))
        writer.writerows(pairs)
    (directory / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(gpu, "failures", len(errors), "of", len(rows), "report", directory / "report.json")
    for group in ("cold_all", "hit_all", "swap_all", "cold_A3", "walk_6", "enter_80"):
        print(group, stats[group])
    if errors:
        print(errors[:2])
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--against", choices=("original", "precomputed", "portable"), default="original")
    parser.add_argument("--variant", choices=("portable", "precomputed", "extended"), default="portable")
    parser.add_argument("--adapter", choices=check.VENDORS, default="nvidia")
    parser.add_argument("--coverage", choices=("none", "quick", "full"), default="quick")
    parser.add_argument("--variants", action="store_true")
    parser.add_argument("--rounds", type=int, default=24)
    parser.add_argument("--warm", type=int, default=3)
    parser.add_argument("--timeout", type=int, default=1200)
    parser.add_argument("--prepare-only", action="store_true", help="check input and W3.1 oracle without GPU")
    opts = parser.parse_args()
    if opts.rounds < 1 or opts.warm < 0:
        parser.error("invalid rounds or warm-up")
    compare(opts)
