// Public 574601 result, bound as SRVs by the billboard pass.
#include "contract.hlsli"
struct Cluster { uint words[256]; };
StructuredBuffer<uint> counts : register(t4);
StructuredBuffer<Cluster> bins : register(t5);

int2 pairOf(uint p) {
    return int2(p & 65535, p >> 16);
}

bool readGuide(out uint area, out uint valid, out uint approx) {
    area = valid = approx = 0;
    uint nc, nb, stride;
    counts.GetDimensions(nc, stride);
    bins.GetDimensions(nb, stride);
    if (min(nc, nb) < 4) return false;
    uint c = counts[0];
    if ((c & 63) + ((c >> 6) & 1023) + ((c >> 16) & 255) + (c >> 24) > WF_LIMIT)
        return false;
    if (bins[0].words[WF_STATUS] != (WF_VERSION | WF_GUIDING)) return false;
    area = bins[0].words[WF_AREA];
    uint flags = bins[0].words[WF_FLAGS];
    valid = (flags >> 8) & 255;
    approx = (flags >> 16) & 255;
    return area >= 1 && area <= 136 && valid != 0 && (approx & ~valid) == 0;
}

uint guideLabel(uint slot) {
    return (bins[0].words[WF_IDS + (slot >> 2)] >> (8 * (slot & 3))) & 255;
}
