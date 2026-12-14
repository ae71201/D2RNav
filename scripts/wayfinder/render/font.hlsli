// The two encodings share the same label IDs and text source.
#include "atlas.hlsli"
float textCoverage(uint label, float2 pos) {
    uint n = widths[label];
#if NAV_STYLE == NAV_EDGE
    // Edge receives the unscaled caption offset in 1080p pixels.
    uint2 p = uint2(int2(floor(pos + float2(n * 12, 13))));
    if (p.y >= 26 || p.x >= n * 24) return 0;
    uint c = (wordsById[label] >> ((p.x / 24) * 8)) & 255;
    uint index = p.y * 24 + p.x % 24;
    uint word = index / 10;
    uint packed = yahei23[c * 16 + word / 4][word % 4];
    return ((packed >> ((index % 10) * 3)) & 7) / 7.;
#else
    bool small = camera[1].w > (1. / 900.);
    uint cell = small ? 13 : 20;
    uint h = small ? 16 : 22;
    uint2 p = uint2(int2(floor(pos * (small ? 2./3. : 1.) + float2(n * cell, h) * .5)));
    if (p.y >= h || p.x >= n * cell) return 0;
    uint i = small ? p.x / 13 : p.x / 20;
    uint c = (wordsById[label] >> (i * 8)) & 255;
    uint x = p.x - cell * i;
    float coverage;
    [branch] if (small) {
        uint row = compact[c * 4 + (p.y >> 2)][p.y & 3];
        coverage = ((row >> (x * 2)) & 3) / 3.;
    } else {
        uint row = regular[c * 11 + (p.y >> 1)][2 * (p.y & 1) + uint(x >= 10)];
        coverage = ((row >> ((x % 10) * 3)) & 7) / 7.;
    }
    return coverage;
#endif
}
