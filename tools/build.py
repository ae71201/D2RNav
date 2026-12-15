"""Build one D2RNav mode or all three from source into artifacts/build/."""
import argparse
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from tempfile import TemporaryDirectory

from nav import BUILD, CACHE, MODES, common_files, replace_file, selected, write_mod
from verify import metadata


def build(target="all", locale=None, selection=None):
    from nav_compute import compile_compute
    from nav_graphics import compile_graphics

    modes = selected(target)
    folder = BUILD / target
    folder.mkdir(exist_ok=True, parents=True)
    common = common_files()
    kinds = {m: "edge" if m == "edge" else "panel" for m in modes}
    with TemporaryDirectory(dir=BUILD) as tmp, ThreadPoolExecutor(max_workers=3) as pool:
        work = Path(tmp)
        kernels = {k: pool.submit(compile_compute, k, work / ("cs-" + k), CACHE, selection)
                   for k in set(kinds.values())}
        pixels = {m: pool.submit(compile_graphics, m, work / ("ps-" + m), CACHE, locale)
                  for m in modes}
        for m in modes:
            write_mod(work, m, common, kernels[kinds[m]].result(), pixels[m].result())
        metadata(work, modes, write=True)
        for file in work.iterdir():
            if file.is_file():
                replace_file(file, folder / file.name)
    print(folder)
    return folder


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", nargs="?", choices=("all", *MODES), default="all")
    parser.add_argument("--locale", type=Path, help="JSON caption overrides, keyed by numeric ID")
    parser.add_argument("--targets", type=Path, help="JSON visible target IDs in preferred order, keyed by area")
    args = parser.parse_args()
    build(args.target, args.locale, args.targets)
