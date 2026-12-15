"""Common SHAD envelope checks, independent of the compute build toolchain."""
from hashlib import sha256
import struct


def u32(buffer, offset):
    return struct.unpack_from("<I", buffer, offset)[0]


def replace_permutation(blob, code, expected):
    """Preserve a single-permutation SHAD envelope and update each length."""
    data = bytearray(blob)
    def word(i):
        return struct.unpack_from("<I", data, i)[0]
    table = data.index(b"PRM[PRM[")
    start = table + word(table+20) + word(table+28)
    offset = start + 92
    if (word(table+8) != 1 or start+word(start+24) != len(blob)
            or sha256(data[offset:]).hexdigest() != expected):
        raise ValueError("Unexpected SHAD permutation layout or source bytecode")
    delta = len(code) - len(data) + offset
    for pos in (24, table-4, table+24, start+12, start+24, start+84):
        struct.pack_into("<I", data, pos, word(pos)+delta)
    data[offset:] = code
    if word(24) != len(data) or data[offset:] != code:
        raise ValueError("Bad SHAD envelope")
    return bytes(data)
