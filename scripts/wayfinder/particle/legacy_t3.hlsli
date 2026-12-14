// Read-only adapter for the T3 replay data. The HD bin layout is different.
struct Cluster { uint words[256]; };
StructuredBuffer<uint> counts : register(t4);
StructuredBuffer<Cluster> bins : register(t5);

uint readArea() {
    uint nc, nb, stride;
    counts.GetDimensions(nc, stride);
    bins.GetDimensions(nb, stride);
    if (!nb || !nc) discard;
    uint c = counts[0];
    bool busy = (c & 63) + ((c >> 6) & 1023) + ((c >> 16) & 255) + (c >> 24) > 216;
    // Match the producer's seed cache validation and reject stale navigation.
    uint seed = bins[0].words[217];
    uint mode = bins[0].words[243];
    bool valid = bins[0].words[216] == 0x54334d31u && bins[0].words[218] == ~seed &&
                 bins[0].words[236] == 0x4e415631u && bins[0].words[238] == seed &&
                 (mode == 4 || mode == 5);
    return valid && !busy ? bins[0].words[239] : 0;
}

uint2 readLabels(uint area) {
    uint2 ids;
    [branch] if (area <= 39) ids = uint2(targets[area], 0);
    else ids = uint2(bins[0].words[235], bins[0].words[229]);
    return ids;
}

int2 pairOf(uint p) {
    return int2(p & 65535, p >> 16);
}

struct ParticlePanel {
    uint area, count;
    uint2 labels;
};

ParticlePanel readPanel() {
    ParticlePanel panel;
    panel.area = readArea();
    panel.labels = readLabels(panel.area);
    uint v = panel.labels.y ? panel.labels.y : panel.labels.x;
    panel.count = panel.labels.x ? (panel.labels.y ? 4 : 0) +
        ((v >> 24) ? 4 : (v >> 16) ? 3 : (v >> 8) ? 2 : 1) : 0;
    return panel;
}

ParticleTarget readTarget(ParticlePanel panel, uint index) {
    ParticleTarget t;
    uint2 labels = panel.labels;
    t.id = ((index < 4 ? labels.x : labels.y) >> (8 * (index & 3))) & 255;
    // T3 reserves 224. The upper bank starts at 225, not 224.
    uint raw = bins[0].words[(index < 4 ? 244 : 225 - 4) + index];
    if (!raw || t.id == 0 || t.id > 172 || !widths[min(t.id, 172u)]) discard;
    int2 hero = pairOf(bins[0].words[242]) - pairOf(bins[0].words[240]);
    t.offset = pairOf(raw - 1) - hero;
    if (any(abs(t.offset) > 1600)) discard;
    t.approximate = panel.area > 39 && (bins[0].words[232] & (1u << index));
    return t;
}
