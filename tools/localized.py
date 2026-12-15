"""Stage the three default MODs and their English and Korean release assets."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

import nav
from scripts.wayfinder.core.captions import CONFIG, read_table
from verify import check, verify_archives


OUTPUT = nav.ROOT / "artifacts/localized"
LOCALES = {lang: nav.ROOT / f"tools/display/locales/{lang}.json" for lang in ("enUS", "koKR")}


def filename(mode, lang):
    suffix = f"-{lang}" if lang else ""
    return nav.MODES[mode] + suffix + ".zip"


def checksums(folder):
    """Require the original internal paths and byte-identical non-Resolve files."""
    sums = []
    pixels = set()
    for mode in nav.MODES:
        root = nav.prefix(mode)
        source = nav.PACKAGES / filename(mode, "")
        original = nav.read_zip(source, root)
        for lang in ("", *LOCALES):
            path = folder / filename(mode, lang)
            raw = path.read_bytes()
            if not lang:
                check(raw == source.read_bytes(), f"{path.name}: default archive changed")
            files = nav.read_zip(path, root)
            check(files.keys() == original.keys(), f"{path.name}: different file list")
            changed = {k for k in files if files[k] != original[k]}
            check(changed == ({nav.PS} if lang else set()), f"{path.name}: changes {changed}")
            pixel = nav.digest(files[nav.PS])
            check(pixel not in pixels, f"{path.name}: duplicate Resolve")
            pixels.add(pixel)
            sums.append(f"{nav.digest(raw)}  {path.name}\n")
    return "".join(sums).encode("ascii")


def localized(verify_only=False):
    verify_archives()
    check(OUTPUT.resolve() == OUTPUT, "Unexpected release output path")
    allowed = {filename(m, lang) for m in nav.MODES for lang in ("", *LOCALES)} | {"SHA256SUMS"}
    if OUTPUT.exists():
        check(all(p.name in allowed and p.is_file() and p.resolve() == p for p in OUTPUT.iterdir()),
              "Unexpected file in localized output")
    if not verify_only:
        from nav_graphics import compile_graphics

        ids = read_table(CONFIG / "locales/sgCN.json").keys()
        for lang, path in LOCALES.items():
            check(read_table(path).keys() == ids, f"{lang}: incomplete language table")
        OUTPUT.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=OUTPUT.parent) as temp:
            work = Path(temp)
            with ThreadPoolExecutor(max_workers=3) as pool:
                jobs = {(m, lang): pool.submit(compile_graphics, m, work / lang / m, nav.CACHE,
                                               locale=path)
                        for lang, path in LOCALES.items() for m in nav.MODES}
                for mode in nav.MODES:
                    source = nav.PACKAGES / filename(mode, "")
                    (work / source.name).write_bytes(source.read_bytes())
                    files = nav.read_zip(source, nav.prefix(mode))
                    for lang in LOCALES:
                        files[nav.PS] = jobs[mode, lang].result()
                        nav.write_zip(work / filename(mode, lang), files, nav.prefix(mode))
            (work / "SHA256SUMS").write_bytes(checksums(work))
            for name in sorted(allowed):
                nav.replace_file(work / name, OUTPUT / name)
    check(checksums(OUTPUT) == (OUTPUT / "SHA256SUMS").read_bytes(), "Invalid localized SHA256SUMS")
    print(f"{OUTPUT}: {len(allowed)-1} MODs and SHA256SUMS verified")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="Only verify existing release assets")
    localized(parser.parse_args().verify)
