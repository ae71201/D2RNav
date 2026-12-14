"""Verify release packages or local builds, optionally creating D3D12 pipelines."""
import argparse

from nav import BUILD, CACHE, MODES, PACKAGES, selected
from verify import metadata, replay


def test(folder, modes, gpu=False):
    metadata(folder, modes)
    replay()
    if gpu:
        from nav_gpu import check_gpu
        check_gpu(folder, CACHE, modes)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", nargs="?", choices=("all", *MODES), default="all")
    parser.add_argument("--gpu", action="store_true")
    parser.add_argument("--built", action="store_true", help="Check artifacts/build/<target>")
    args = parser.parse_args()
    if args.built or args.target != "all":
        test(BUILD / args.target, selected(args.target), args.gpu)
    else:
        test(PACKAGES, tuple(MODES), args.gpu)
