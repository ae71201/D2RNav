// Layout in 1920-wide reference coordinates. Keep adjacent scanlines
// identical. Bits 120..191 (slots 3..5) sit to the left of the main
// packet. Bits 192..239 (slots 6..7) sit to the right of the tile map.
float lineCentre(uint i) {
    uint col = i < 120 ? 72+i : i < 192 ? i-120 : i < 240 ? i+48 : i-48;
    return (96. + (col+.5)*6.) / 1920.;
}
uint lineBit(uint col) {
    return col < 72 ? col+120 : col < 192 ? col-72 : col < 240 ? col+48 : col-48;
}
// Keep at least one physical column per cell at narrow render scales.
float2 signalUV(uint i, bool narrow) {
    uint x = i % 120, y = (i / 120) * 2 + ((x >> 1) & 1);
    return (float2(narrow ? 780 : 834, 0) + (float2(2 * (x >> 2) + (x & 1), y) + .5)
            * float2(narrow ? 6. : 4.2, 4.5)) / float2(1920, 1080);
}
uint checksum12(uint meta, uint4 a, uint4 b) {
    uint z = meta * 0x9e3779b9u + a.x * 0x85ebca6bu + a.y * 0xc2b2ae35u
           + a.z * 0x27d4eb2du + a.w * 0x165667b1u + b.x * 0xd3a2646du
           + b.y * 0xfd7046c5u + b.z * 0xb55a4f09u + b.w * 0x94d049bbu;
    z ^= z >> 16;
    uint4 fold = a ^ b;
    uint parity = countbits(meta ^ fold.x ^ fold.y ^ fold.z ^ fold.w) & 1;
    // Check metadata separately. A damaged mask changes which words are read.
    return ((z ^ (z >> 12)) & 1023) | ((countbits(meta) & 1) << 10) | (parity << 11);
}
float2 fraction8(uint k) {
    return float2(int(k << 28) >> 28, int(k << 24) >> 28) / 16.;
}
