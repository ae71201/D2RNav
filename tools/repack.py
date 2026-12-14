"""Extract verified packages into a new directory and optionally re-create each ZIP."""
from pathlib import Path
import argparse
import zipfile
from verify import ROOT, verify_archives


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    verify_archives()
    args.output.mkdir(parents=True, exist_ok=False)
    for package in sorted((ROOT / "packages").glob("D2RNav?-Hell.zip")):
        with zipfile.ZipFile(package) as source:
            names = sorted(source.namelist())
            for name in names:
                target = (args.output / name).resolve()
                if not target.is_relative_to(args.output.resolve()):
                    raise ValueError(name)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(source.read(name))
        out = args.output / package.name
        with zipfile.ZipFile(out, "w") as archive:
            for name in names:
                archive.writestr(zipfile.ZipInfo(name), (args.output / name).read_bytes(),
                                 zipfile.ZIP_DEFLATED)
        print(out, "identical ZIP" if out.read_bytes() == package.read_bytes()
              else "different ZIP encoding, check zlib version")


if __name__ == "__main__":
    main()
