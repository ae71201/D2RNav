// HD12/13 capture adapter. Keep all physical bin offsets out of the wire format.
struct Cluster { uint words[256]; };
StructuredBuffer<uint> counts : register(t4);
StructuredBuffer<Cluster> bins : register(t5);

int2 pairOf(uint value) {
    return int2(value & 65535, value >> 16);
}

uint readLevel() {
    uint n, m, stride;
    counts.GetDimensions(n, stride);
    bins.GetDimensions(m, stride);
    if (min(n, m) < 4) discard;
    uint c = counts[0];
    if ((c & 63) + ((c >> 6) & 1023) + ((c >> 16) & 255) + (c >> 24) > 216) discard;
    uint level = bins[0].words[239];
    if (bins[0].words[236] != 0x4e415631u || !level || level > 136) discard;
    return level;
}

int2 readHero() {
    uint smooth = bins[0].words[228];
    return pairOf(smooth ? smooth : bins[0].words[242]) - pairOf(bins[0].words[240]);
}

uint readMotion() {
    return bins[0].words[229] & 255;
}

uint readPin(uint level, uint slot) {
    uint raw = bins[0].words[244 + slot];
    // T3: object 242, not the nearby chest 332. Match the old encoding exactly
    // so corrected producers and absent pins pass through unmodified.
    if (level == 102 && slot == 1 && raw == 1 + 124 + (38u << 16))
        return 1 + 40 + (65u << 16);
    return raw;
}
