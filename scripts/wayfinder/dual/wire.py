"""CPU reference for the logical HD chroma packet, independent of raster layout (one byte per bit)."""

from pathlib import Path
import re
from struct import unpack_from


GUIDING = 0x57460103
PRIMES = (0x85ebca6b, 0xc2b2ae35, 0x27d4eb2d, 0x165667b1,
          0xd3a2646d, 0xfd7046c5, 0xb55a4f09, 0x94d049bb)
EMPTY = bytes(240)
_DIGITS = b"01" + b"?" * 254


def _labels():
    source = Path(__file__).resolve().parents[1] / "core/map/targets.hlsli"
    text = source.read_text(encoding="utf-8")
    table = re.search(r"routeIds\[137\]\s*=\s*\{([^}]+)\}", text)[1]
    first = [int(v.strip().removesuffix("u"), 0) for v in table.split(",")]
    if len(first) != 137:
        raise ValueError("Unexpected core route table")
    # Mirrors tailIds. Compare against every actual eight-ID publication.
    tail = {76: 78, 78: 77, 80: 92 | 79 << 8, 81: 92 | 80 << 8, 92: 80}
    return tuple((base | tail.get(i, 0) << 32).to_bytes(8, "little")
                 for i, base in enumerate(first))


LABELS = _labels()


def checksum(meta, data):
    # A folded product alone can miss a single flipped coordinate bit.
    # Metadata parity also catches a mask change which would alter the
    # set of words read before total parity is computed.
    z = meta * 0x9e3779b9
    parity = meta
    for p, n in zip(PRIMES, data, strict=True):
        z += p * n
        parity ^= n
    z &= 0xffffffff
    z ^= z >> 16
    return (((z ^ (z >> 12)) & 1023) | ((meta.bit_count() & 1) << 10)
            | ((parity.bit_count() & 1) << 11))


def encode(row):
    """Produce exactly 240 binary byte values from a WF1 word array or a 4096-byte frame."""
    if isinstance(row, (bytes, bytearray)):
        row = unpack_from("<1024I", row)
    if row[236] != GUIDING or not 1 <= row[239] <= 136:
        return EMPTY
    valid = row[225] >> 8 & 255
    approx = row[225] >> 16 & 255
    if not valid or approx & ~valid:
        return EMPTY
    meta = row[239] | valid << 8 | approx << 16 | (row[229] & 255) << 24
    ox = (row[240] & 65535) - (row[228] & 65535)
    oy = (row[240] >> 16) - (row[228] >> 16)
    data = [0] * 8
    for slot in range(8):
        if valid & (1 << slot):
            raw = row[244 + slot]
            x, y = (raw & 65535) + ox + 2048, (raw >> 16) + oy + 2048
            if not (0 <= x < 4096 and 0 <= y < 4096):
                return EMPTY
            data[slot] = x | y << 12
    value = 9 | checksum(meta, data) << 4 | meta << 16
    for slot, target in enumerate(data):
        value |= target << (48 + 24 * slot)
    return bytes((value >> bit) & 1 for bit in range(240))


def decode(bits):
    """Independently read little-endian fields. Absent upper bank and unused slots are zero."""
    if len(bits) not in (120, 240):
        return None
    try:
        packed = int(bytes(bits)[::-1].translate(_DIGITS), 2)
    except ValueError:
        return None
    return decode_packed(packed)


def decode_packed(packed):
    """Read packed bits without touching slots absent from the received mask."""
    if packed & 15 != 9:
        return None
    area, valid, approx, motion = ((packed >> offset) & 255 for offset in (16, 24, 32, 40))
    if not 1 <= area <= 136 or not valid or approx & ~valid:
        return None
    targets = [None] * 8
    data = [0] * 8
    for slot, label in enumerate(LABELS[area]):
        if not valid & (1 << slot):
            continue
        if not label:
            return None
        offset = 48 + 24 * slot
        x, y = (packed >> offset) & 4095, (packed >> (offset + 12)) & 4095
        data[slot] = x + y * 4096
        targets[slot] = (label, x - 2048, y - 2048)
    if checksum((packed >> 16) & 0xffffffff, data) != ((packed >> 4) & 4095):
        return None
    return dict(area=area, valid=valid, approx=approx, motion=motion, targets=targets)
