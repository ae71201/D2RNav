// Proportional captions. All arrays live in the shader's immediate data.
uint runInfo(uint id) {
    return labelRuns[id >> 2][id & 3];
}

float labelWidth(uint id) {
    return min(float(runInfo(id) >> 15), ADAPTIVE_LIMIT);
}

float glyphTexel(uint offset) {
    uint word = glyphPixels[offset >> 6][(offset >> 4) & 3];
    float ink = float((word >> (2 * (offset & 15))) & 3) / 3.;
#if NAV_STYLE == NAV_EDGE
    // Edge blends the squared energies before converting back to colour.
    return ink * ink;
#else
    return ink;
#endif
}

float glyphColumn(uint letter, int2 p, float fraction) {
    p -= int2(letter >> 14, (letter >> 9) & 31);
    if (uint(p.x) >= TILE_X || p.y < -1 || p.y >= int(TILE_Y)) return 0.;
    uint base = (letter & 511) * TILE_X * TILE_Y + uint(p.x);
    uint y0 = uint(max(0, p.y)), y1 = min(TILE_Y - 1, uint(p.y + 1));
    float upper = p.y < 0 ? 0. : glyphTexel(base + y0 * TILE_X);
    float lower = y1 == y0 && p.y >= 0 ? 0. : glyphTexel(base + y1 * TILE_X);
    return lerp(upper, lower, fraction);
}

float textCoverage(uint id, float2 pos) {
    uint info = runInfo(id);
    float w = float(info >> 15);
    if (!info || abs(pos.x) >= min(ADAPTIVE_LIMIT, w) * .5 + .5 ||
        abs(pos.y) >= float(TILE_Y) * .5 + .5) return 0.;
    pos.x *= max(w / ADAPTIVE_LIMIT, 1.);
    float2 uv = pos + .5 * (float2(w, TILE_Y) - 1.);
    int2 p = int2(floor(uv));
    float2 f = frac(uv);
    // Find the letter covering the right column of this 2x2 sample.
    // Each vector holds four starts, so 40 characters take <= 4 probes.
    uint x = uint(max(0, p.x + 1));
    uint lo = info & 2047, hi = lo + ((info >> 11) & 15) - 1;
    [loop] while (lo < hi) {
        uint mid = (lo + hi + 1) >> 1;
        if ((glyphStarts[mid].x >> 14) <= x) lo = mid;
        else hi = mid - 1;
    }
    uint4 group = glyphStarts[lo];
    uint k = (group.w >> 14) <= x ? 3 : (group.z >> 14) <= x ? 2 :
             (group.y >> 14) <= x ? 1 : 0;
    uint right = group[k], left = right;
    if ((right >> 14) == x && x != 0) {
        left = k ? group[(k - 1) & 3] : glyphStarts[max(lo,1u) - 1].w;
    }
    return lerp(glyphColumn(left, p, f.y),
                glyphColumn(right, p + int2(1,0), f.y), f.x);
}
