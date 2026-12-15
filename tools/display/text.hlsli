#ifndef ADAPTIVE_TEXT
#if NAV_STYLE == NAV_EDGE
// D2RNavM reconstructs the energy of 2-bit samples before the caller
// converts the paper/ink mixture back to display colours.
float3 typeWeights(float t) {
    float width = max(abs(t), .11 + 1.56 * t * t);
    return float3(.5 * (width - t), 1. - width, .5 * (width + t));
}
float glyphEnergy(uint4 row, int i) {
    uint u = uint(i);
    float a = float((row[(u >> 4) & 3] >> ((u & 15) * 2)) & 3) * (1. / 3.);
    return u < 64 ? a * a : 0;
}
float textCoverage(uint label, float2 pos) {
    if (any(abs(pos) >= float2(33.5, 10.5))) return 0;
#ifdef TEXT_SUBSET
    if (!widths[label]) return 0;
    label = captionIndex(label);
#endif
    float2 p = pos + float2(31.5, 8.5);
    int2 base = int2(floor(p + .5));
    float2 delta = p - base;
    float3 wx = typeWeights(delta.x), wy = typeWeights(delta.y);
    float energy = 0;
    [unroll] for (int j = 0; j < 3; ++j) {
        int y = base.y + j - 1;
        uint4 row = fontRows[label * 18 + uint(clamp(y, 0, 17))];
        float3 v = float3(glyphEnergy(row, base.x - 1), glyphEnergy(row, base.x),
                          glyphEnergy(row, base.x + 1));
        energy += uint(y) < 18 ? wy[j] * dot(wx, v) : 0;
    }
    return saturate(energy);
}
#else
float textCoverage(uint label, float2 pos) {
    uint n = widths[label];
    bool small = camera[1].w > (1. / 900.);
    uint cell = small ? 13 : 20;
    uint h = small ? 16 : 22;
    uint2 p = uint2(int2(floor(pos * (small ? 2./3. : 1.) + float2(n * cell, h) * .5)));
    if (p.y >= h || p.x >= n * cell) return 0;
    uint i = small ? p.x / 13 : p.x / 20;
    uint c = (wordsById[label] >> (i * 8)) & 255;
    uint x = p.x - cell * i;
    [branch] if (small) {
        uint row = compact[c * 4 + (p.y >> 2)][p.y & 3];
        return ((row >> (x * 2)) & 3) / 3.;
    }
    uint row = regular[c * 11 + (p.y >> 1)][2 * (p.y & 1) + uint(x >= 10)];
    return ((row >> ((x % 10) * 3)) & 7) / 7.;
}
#endif

#endif

// A single atlas texel of padding for both effects together. At 720p
// the panel uses 13x16 cells and one texel spans 1.5 reference pixels.
float textEffect(uint label, float2 pos) {
    float coverage = 0.;
#if TEXT_OUTLINE || TEXT_SHADOW
    float stepPx = 1.;
#if NAV_STYLE != NAV_EDGE && !defined(ADAPTIVE_TEXT)
    if (camera[1].w > (1. / 900.)) stepPx = 1.5;
#endif
#if TEXT_OUTLINE
    [loop] for (uint k = 0; k < (TEXT_SHADOW ? 5 : 4); ++k) {
        float2 d = k < 2 ? float2(k ? 1 : -1,0) : k < 4 ? float2(0,k == 2 ? 1 : -1) : float2(-1,-1);
        float v = textCoverage(label, pos + d * stepPx);
        coverage = max(coverage, k == 4 ? v * .72 : v);
    }
#elif TEXT_SHADOW
    coverage = .72 * textCoverage(label, pos - stepPx.xx);
#endif
#endif
    return coverage;
}
