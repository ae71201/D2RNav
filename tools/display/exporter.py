"""Build a display-only ZIP in memory from a verified local 2.1.0 release."""
from io import BytesIO
from functools import lru_cache
import json
from pathlib import Path
import struct
import sys
from zipfile import BadZipFile, ZipFile
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import nav
from scripts.wayfinder.core.shad import replace_permutation, u32


# The developer tool must be reviewed against each new release. Do not trust
# a replacement ZIP just because someone rewrote its adjacent manifest.
VERSION = "2.1.0"
MANIFEST_SHA256 = "a6477505d7494a2b120b0e1cd21b1b5640e7397133946e3e4a65e2a7130319bc"


@lru_cache(maxsize=3)
def _embedded_source(mode, files):
    """Recreate a pinned ZIP in memory from the shared data and per-mode files."""
    payload = nav.common_files()
    for key, digest in files:
        item = (nav.PACKAGES / "payloads" / digest).read_bytes()
        if nav.digest(item) != digest:
            raise ValueError(f"内置资源校验失败 {key}")
        payload[key] = item
    result = BytesIO()
    nav.write_zip(result, payload, nav.prefix(mode))
    return result.getvalue()


def _source(mode):
    if not isinstance(mode, str) or mode not in nav.MODES:
        raise ValueError("Invalid display mode")
    manifest = (nav.PACKAGES / "manifest.json").read_bytes()
    if nav.digest(manifest) != MANIFEST_SHA256 or nav.version() != VERSION:
        raise ValueError(f"Expected the verified D2RNav {VERSION} release manifest")
    name = nav.MODES[mode]
    record = json.loads(manifest)["modes"][name]
    raw = (_embedded_source(mode, tuple(record["files"].items())) if getattr(sys, "frozen", False)
           else (nav.PACKAGES / (name + ".zip")).read_bytes())
    if nav.digest(raw) != record["sha256"]:
        raise ValueError(f"{name}.zip differs from the verified {VERSION} release")
    return raw


def _pixel(mode, source):
    # Only parse SHAD offsets from the pinned original. Never use an offset
    # supplied by an exported file to decide which bytes may be changed.
    with ZipFile(BytesIO(source)) as archive:
        blob = archive.read(nav.prefix(mode) + nav.PS)
    table = blob.index(b"PRM[PRM[")
    start = table + u32(blob, table + 20) + u32(blob, table + 28)
    if (u32(blob, table + 8) != 1 or start + u32(blob, start + 24) != len(blob)
            or struct.unpack_from("<5Q", blob, start + 44) != (0, 0x3C30, 0, 1, 8)):
        raise ValueError("Unexpected Resolve permutation or bindings")
    return blob, blob[start + 92:]


def original(mode: str) -> bytes:
    return _pixel(mode, _source(mode))[1]


def _interface(code):
    """Read the input/output and resource contracts of FXC ps_5_0 output."""
    if (not isinstance(code, bytes) or len(code) < 32 or code[:4] != b"DXBC"
            or u32(code, 24) != len(code) or u32(code, 28) != 5):
        raise ValueError("Expected FXC Resolve DXBC")
    at = 52
    chunks = {}
    for i, tag in enumerate((b"RDEF", b"ISGN", b"OSGN", b"SHEX", b"STAT")):
        if (at + 8 > len(code) or u32(code, 32 + i*4) != at or code[at:at+4] != tag):
            raise ValueError("Invalid Resolve DXBC chunk table")
        size = u32(code, at + 4)
        if size < 8 or size % 4 or at + 8 + size > len(code):
            raise ValueError("Invalid Resolve DXBC chunk size")
        chunks[tag] = code[at+8:at+8+size]
        at += 8 + size
    shader = chunks[b"SHEX"]
    if at != len(code) or struct.unpack_from("<2I", shader) != (0x50, len(shader) // 4):
        raise ValueError("Expected a ps_5_0 instruction stream")
    rdef = chunks[b"RDEF"]
    if len(rdef) < 16:
        raise ValueError("Missing shader reflection")
    count, offset = struct.unpack_from("<II", rdef, 8)
    if not count or offset + count*32 > len(rdef):
        raise ValueError("Invalid Resolve resource table")
    # Ignore names and compiler flags. Compare type, return type, dimension,
    # sample count / structure stride, register and array size.
    resources = {struct.unpack_from("<6I", rdef, offset + i*32 + 4) for i in range(count)}
    if len(resources) != count:
        raise ValueError("Repeated Resolve binding")
    return chunks[b"ISGN"], chunks[b"OSGN"], resources


def _replace(blob, old, code):
    inputs, outputs, allowed = _interface(old)
    new_inputs, new_outputs, used = _interface(code)
    if inputs != new_inputs or outputs != new_outputs or not used <= allowed:
        raise ValueError("Resolve signature or resource bindings changed")
    return replace_permutation(blob, code, nav.digest(old))


def _report(mode, raw, code, count, changed):
    return dict(version=VERSION, name=nav.MODES[mode], fileCount=count,
                csSha256=nav.digest(raw.read(nav.prefix(mode) + nav.CS)),
                psSha256=nav.digest(code), changedFiles=[nav.PS] if changed else [])


def info(mode: str) -> dict:
    source = _source(mode)
    with ZipFile(BytesIO(source)) as archive:
        report = _report(mode, archive, _pixel(mode, source)[1], len(archive.infolist()), False)
    return dict(report, zipSha256=nav.digest(source))


def _verify(mode, source, generated, expected=None):
    blob, old = _pixel(mode, source)
    ps_path = nav.prefix(mode) + nav.PS
    with ZipFile(BytesIO(source)) as baseline, ZipFile(BytesIO(generated)) as output:
        if baseline.namelist() != output.namelist() or output.comment:
            raise ValueError("Display export must keep the original file list")
        for entry in output.infolist():
            key = entry.filename
            if entry.orig_filename != key or entry.extra or entry.comment:
                raise ValueError(f"Unexpected ZIP metadata in {key}")
            if key == ps_path:
                if entry.file_size > len(generated):
                    raise ValueError("Oversized Resolve shader")
                actual = output.read(entry)
                code = actual[len(blob)-len(old):]
                if expected is not None and code != expected:
                    raise ValueError("Exported Resolve does not match the preview")
                if actual != _replace(blob, old, code):
                    raise ValueError("Resolve SHAD header changed")
            elif (entry.file_size != baseline.getinfo(key).file_size
                  or output.read(entry) != baseline.read(key)):
                raise ValueError(f"Display export modified {key}")
        report = _report(mode, output, code, len(output.infolist()), code != old)
    return dict(report, zipSha256=nav.digest(generated))


def verify(mode: str, generated: bytes) -> dict:
    """Check all entries and the Resolve envelope against the trusted archive."""
    source = _source(mode)
    try:
        return _verify(mode, source, generated)
    except (BadZipFile, RuntimeError, EOFError, zlib.error) as exc:
        raise ValueError("Invalid display archive") from exc


def package(mode: str, code: bytes) -> bytes:
    """Only replace the previewed pixel shader. No workspace files are written."""
    source = _source(mode)
    blob, old = _pixel(mode, source)
    replacement = _replace(blob, old, code)
    files = nav.read_zip(BytesIO(source), nav.prefix(mode))
    files[nav.PS] = replacement
    buffer = BytesIO()
    nav.write_zip(buffer, files, nav.prefix(mode))
    output = buffer.getvalue()
    _verify(mode, source, output, code)
    return output
