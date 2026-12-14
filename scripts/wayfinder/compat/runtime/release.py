"""Replay the built WayfinderCore against frozen 128-worker reference shaders.

Run --adapter nvidia before --adapter intel for the default original control.
Use --against portable for same-adapter paired timings on either GPU.
"""

import argparse
import sys

sys.dont_write_bytecode = True
import core128


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adapter", choices=core128.check.VENDORS, default="nvidia")
    parser.add_argument("--against", choices=("original", "portable"), default="original")
    parser.add_argument("--timeout", type=int, default=1200)
    parser.add_argument("--quick", action="store_true", help="use the smaller 1,069-frame reference")
    parser.add_argument("--prepare-only", action="store_true", help="prepare the oracle without GPU dispatch")
    args = parser.parse_args()
    # Match the archived HD13 captures exactly, including warm-up and variant order.
    args.coverage = "quick" if args.quick else "full"
    args.variants = not args.quick
    args.rounds, args.warm, args.variant = 24, 3, "release"

    live = core128.OUT.parents[1] / "WayfinderCore/combined.dxil"
    frozen = core128.SHADERS / args.against / "combined.dxil"
    candidate, control = live.read_bytes(), frozen.read_bytes()
    if not candidate or not control:
        raise ValueError("Empty compute shader input")
    sha = core128.digest(candidate)
    work = core128.OUT / "release" / sha[:16]
    print("Release", sha, args.against, core128.digest(control), "output", work, flush=True)
    if candidate == control:
        print("Warning: identical shaders, this measures repeatability only", flush=True)

    # Leave core128.OUT pointing at the read-only HD13 reference cache.
    # Isolate the simulator, compiler, PSO cache, exported captures and reports.
    core128.WORK = core128.check.OUT = core128.bench.OUT = core128.fixtures.OUT = work
    core128.SHADERS = work / "inputs"
    for name, data in ((args.variant, candidate), (args.against, control)):
        path = core128.SHADERS / name / "combined.dxil"
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            path.write_bytes(data)
        elif path.read_bytes() != data:
            raise ValueError(f"Archived shader has changed: {path}")
    core128.compare(args)


if __name__ == "__main__":
    main()
