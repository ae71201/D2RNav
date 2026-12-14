"""Build, validate and update the three local packages. Never publish or install."""
import argparse
import shutil
from tempfile import TemporaryDirectory
from pathlib import Path

from build import build
from nav import MODES, PACKAGES, replace_file, version
from test import test
from verify import verify_archives


def promote(folder):
    names = [name + ".zip" for name in MODES.values()] + ["manifest.json", "SHA256SUMS"]
    PACKAGES.mkdir(exist_ok=True)
    unexpected = [p.name for p in PACKAGES.iterdir() if p.name not in names]
    if unexpected:
        raise ValueError(f"Unexpected files in packages/: {unexpected}")
    # Keep existing packages intact until all three candidates pass. Roll back
    # individual replacements if a file is locked or the final read-back fails.
    with TemporaryDirectory(dir=folder.parent) as tmp:
        backup = Path(tmp)
        changed = []
        try:
            for name in names:
                dest = PACKAGES / name
                if dest.exists():
                    shutil.copyfile(dest, backup / name)
                replace_file(folder / name, dest)
                changed.append(dest)
            verify_archives()
        except BaseException:
            for dest in reversed(changed):
                old = backup / dest.name
                if old.exists():
                    replace_file(old, dest)
                else:
                    dest.unlink()
            raise
    print(f"D2RNav v{version()} ready in {PACKAGES}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gpu", action="store_true", help="Check D3D12 pipelines before replacing packages")
    args = parser.parse_args()
    folder = build()
    test(folder, tuple(MODES), args.gpu)
    promote(folder)
