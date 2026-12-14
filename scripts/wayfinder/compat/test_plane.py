"""Check HD13's generated seed search against exact integer lattice bounds.

The candidate side simulates HLSL uint2 arithmetic in low/high word order.
The oracle inverts the four corners of the search rectangle, without using
the candidate's centers, rounding, table entries or search radii.
"""

import json
from math import gcd
from pathlib import Path
from random import Random
import re
import unittest

if __package__:
    from .experiment import generate_tables, plane
else:
    from experiment import generate_tables, plane


ART = Path(__file__).resolve().parents[3] / "artifacts"
A = 0x6AC690C5
B = 1 << 32
MASK = B - 1
M = A * B - 1
RANDOM_PER_K = 12000


def split(n):
    return n & MASK, (n >> 32) & MASK


def high(a, b):
    a0, a1, b0, b1 = a & 65535, a >> 16, b & 65535, b >> 16
    mid = a0 * b1 + ((a0 * b0) >> 16)
    return a1 * b1 + (mid >> 16) + ((a1 * b0 + (mid & 65535)) >> 16)


def add(a, b):
    lo = (a[0] + b[0]) & MASK
    return lo, (a[1] + b[1] + (lo < a[0])) & MASK


def negate(a):
    return -a[0] & MASK, (~a[1] + (a[0] == 0)) & MASK


def mul(a, b):
    hi = high(a[0], b[0]) + a[0] * b[1] + a[1] * b[0]
    return (a[0] * b[0]) & MASK, hi & MASK


def quotient(slope, u0, fraction):
    low = (slope[0] * u0) & MASK
    carry = ((low + fraction) & MASK) < low
    q = (high(slope[0], u0) + carry + slope[1] * u0) & MASK
    return q, slope[1] & -int(q != 0)


def candidate(row, u0):
    x, y, u, v, x0, y0, f, h, ri, rj = row
    qi, qj = quotient(negate(split(u)), u0, f), quotient(split(x), u0, h)
    assert qi == split((f - u * u0) // B)
    assert qj == split((h + x * u0) // B)
    xx = split(x0 - ri * x - rj * u)
    yy = split(y0 - ri * y - rj * v)
    dx, dy, du, dv = map(split, (x, y, u, v))
    xx = add(add(xx, mul(qi, dx)), mul(qj, du))
    yy = add(add(add(yy, mul(qi, dy)), mul(qj, dv)), negate(mul((A, 0), (u0, 0))))
    found = []
    for _ in range(2 * ri + 1):
        tx, ty = xx, yy
        for _ in range(2 * rj + 1):
            if not tx[1] and not ty[1] and ty[0] < A:
                found.append((tx[0], ty[0]))
            tx, ty = add(tx, du), add(ty, dv)
        xx, yy = add(xx, dx), add(yy, dy)
    return sorted(found)


def basis(power):
    """An exact reduced basis for y = A**power * x mod M."""
    x, y, u, v = 1, pow(A, power, M), 0, M
    while True:
        if x*x + y*y > u*u + v*v:
            x, y, u, v = u, v, x, y
        norm = x*x + y*y
        dot = x*u + y*v
        if 2*abs(dot) <= norm:
            break
        q = (2*dot + norm) // (2*norm)
        u, v = u - q*x, v - q*y
    if x*v - u*y < 0:
        u, v = -u, -v
    assert x*v - u*y == M
    return x, y, u, v


def rectangle(base, shift, height=A):
    """Enumerate [0,B) x [0,height) under the affine lattice constraint."""
    x, y, u, v = base
    # i = (v*X - u*(Y-shift))/M, j = (x*(Y-shift) - y*X)/M.
    # Extreme integer bounds use ceil at minimum and floor at maximum.
    i0 = u * shift
    j0 = -x * shift
    ix, iy = v * MASK, -u * (height - 1)
    jx, jy = -y * MASK, x * (height - 1)
    imin = (i0 + min(0, ix) + min(0, iy) + M - 1) // M
    imax = (i0 + max(0, ix) + max(0, iy)) // M
    jmin = (j0 + min(0, jx) + min(0, jy) + M - 1) // M
    jmax = (j0 + max(0, jx) + max(0, jy)) // M
    found = []
    for i in range(imin, imax + 1):
        for j in range(jmin, jmax + 1):
            xx, yy = i*x + j*u, i*y + j*v + shift
            if 0 <= xx < B and 0 <= yy < height:
                found.append((xx, yy))
    return sorted(found)


def edges(k, row, bias):
    x, _, u, _, _, _, f, h, _, _ = row
    values = {0, A, B // 2, MASK, bias // A}
    # Hit the nearest reachable residues on both sides of a carry boundary.
    for t, offset in ((-u, f), (x, h)):
        g = gcd(t, B)
        inv = pow(t // g, -1, B // g)
        for q in (-1, 0, 1):
            values.add((q - offset // g) * inv % (B // g))
    for xx in (0, 1, MASK - 1, MASK):
        values.add(((pow(A, k+1, M) * xx + bias) % M) // A)
    # B*A = 1 mod M, so fixing Y gives another lattice in (X, u0).
    for yy in (0, 1, A-2, A-1):
        values.update(u0 for _, u0 in rectangle(basis(k), B * (bias - yy) % M, B))
    return sorted({(n + d) & MASK for n in values for d in (-1, 0, 1)})


class PlaneTests(unittest.TestCase):
    def test_uint2(self):
        special = (0, 1, 65535, 65536, A, 1 << 31, MASK, B, M, (1 << 63), B*B-1, -1, -B-1)
        for a in special:
            self.assertEqual(negate(split(a)), split(-a))
            for b in special:
                self.assertEqual(mul(split(a), split(b)), split(a*b))
                self.assertEqual(add(split(a), split(b)), split(a+b))

    def test_table_layout(self):
        source = (ART / "WayfinderHD13/nav.hlsl").read_text(encoding="utf-8")
        declaration, rows = generate_tables(source)
        table = [tuple(map(int, re.findall(r"(\d+)u", r)))
                 for r in re.findall(r"uint4\(([^)]*)\)", declaration)]
        self.assertEqual(len(table), 44)
        for k, row in rows.items():
            idx = 4 * (k-5 if 6 <= k <= 11 else {4: 0, 16: 7, 25: 8, 37: 9, 41: 10}[k])
            x, y, u, v, x0, y0, f, h, ri, rj = row
            self.assertEqual(table[idx:idx+4], [
                split(x) + split(y), split(u) + split(v),
                split(x0 - ri*x - rj*u) + split(y0 - ri*y - rj*v),
                (f, h, 2*ri + 1, 2*rj + 1),
            ])

    def test_plane(self):
        source = (ART / "WayfinderHD13/nav.hlsl").read_text(encoding="utf-8")
        meta = re.search(r"campMeta\[56\]\s*=\s*\{([^}]+)\}", source)
        slots = list(map(int, re.findall(r"\d+", meta[1])))[5::7]
        ks = set(slots[:6]) | {n+d for n in slots[6:] for d in range(-2, 3)}
        self.assertEqual(ks, {4, 6, 7, 8, 9, 10, 11, 16, 25, 37, 41})
        stats = {}
        for k in sorted(ks):
            row = plane(k)
            x, y, u, v, _, _, f, h, ri, rj = row
            step = pow(A, k+1, M)
            bias = 666 * pow(A, k, M) % M
            self.assertEqual((x*v - u*y, (x*step-y) % M, (u*step-v) % M), (M, 0, 0))
            self.assertLess(max(abs(x), abs(u)), B)
            self.assertTrue(0 <= f < B and 0 <= h < B)
            # Center error <= 1/2 + 1/B + |slope|/M. Bound the final window
            # with integer arithmetic, including worst-case truncation.
            for slope, other, radius in ((u, v, ri), (x, y, rj)):
                span = abs(other) * MASK + abs(slope) * (A-1)
                self.assertLess((span + M + 2*abs(slope))*B + 2*M, 2*M*B*(radius+1))
            rng = Random(0x13D20000 + k)
            boundary = edges(k, row, bias)
            oracle = basis(k+1)
            hits = 0
            for u0 in boundary + [rng.randrange(B) for _ in range(RANDOM_PER_K)]:
                actual = candidate(row, u0)
                expected = rectangle(oracle, (bias - A*u0) % M)
                self.assertEqual(actual, expected, (k, u0))
                for xx, yy in actual:
                    seed = ((xx - 667) * 0x8A3E6E0D) & MASK
                    self.assertEqual((seed*A + 667) & MASK, xx)
                    self.assertEqual((step*xx + bias - A*u0 - yy) % M, 0)
                    # Replay roomSeed's multiply-with-carry recurrence. Its
                    # low and high words must equal the two solved coordinates.
                    state = xx, 666
                    for _ in range(k):
                        lo, hi = state
                        state = add(((lo*A) & MASK, high(lo, A)), (hi, 0))
                    self.assertEqual(state, (u0, yy))
                hits += len(actual)
            stats[k] = {"boundary": len(boundary), "random": RANDOM_PER_K,
                        "visits": (2*ri+1)*(2*rj+1), "points": hits}
        total = sum(r["boundary"] + r["random"] for r in stats.values())
        if __name__ == "__main__":
            out = ART / "WayfinderCompat/math"
            out.mkdir(parents=True, exist_ok=True)
            report = {"tests": total, "mismatches": 0, "rng_roundtrips": sum(
                s["points"] for s in stats.values()), "by_k": stats}
            (out / "planes.json").write_text(json.dumps(report, indent=2) + "\n")
            print(f"{total} exact plane comparisons passed")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("The plane tests require Python assertions")
    unittest.main()
