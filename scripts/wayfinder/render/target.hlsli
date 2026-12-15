#include "offset.hlsli"

bool loadGuide(out Guide g) {
    g = (Guide)0;
    if (!readGuide(g.area, g.valid, g.approx)) return false;
    uint position = bins[0].words[WF_FILTERED];
    uint fraction = bins[0].words[WF_FRACTION];
    g.valid &= ~(fraction >> 8);
    if (!g.valid) return false;
    uint code = fraction & 255;
    g.fine = float2(int(code << 28) >> 28, int(code << 24) >> 28) / 16.;
    g.hero = pairOf(position) - pairOf(bins[0].words[WF_ORIGIN]);
    return true;
}

struct Target {
    uint id;
    float2 offset;
    bool approximate, arrived;
};

bool readTarget(Guide g, uint slot, out Target t) {
    t.id = guideLabel(slot);
    t.offset = targetOffset(g, slot);
    t.approximate = ((g.approx >> slot) & 1) != 0;
    t.arrived = isArrived(t.offset, t.approximate);
    return t.id > 0 && t.id < 173;
}
