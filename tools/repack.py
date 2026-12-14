"""Extract and repackage the verified distribution without a compiler or game."""
import argparse
from pathlib import Path

from nav import MODES, PACKAGES, prefix, read_zip, write_zip
from verify import metadata, verify_archives


def repack(output):
    verify_archives()
    output.mkdir(parents=True, exist_ok=False)
    for mode, name in MODES.items():
        source = PACKAGES / (name + ".zip")
        files = read_zip(source, prefix(mode))
        for key, data in files.items():
            path = output / prefix(mode) / key
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        write_zip(output / source.name, files, prefix(mode))
    metadata(output, write=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    repack(parser.parse_args().output)
