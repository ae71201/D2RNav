#include "receiver.hlsli"

struct ParticlePanel {
    uint area, count;
    uint valid, approx;
};

ParticlePanel readPanel() {
    ParticlePanel panel;
    bool guiding = readGuide(panel.area, panel.valid, panel.approx);
    panel.count = guiding ? countbits(panel.valid) : 0;
    return panel;
}

// The producer preserves optional holes. Only the display is compacted:
// select by rank in the mask, preserving slot order and repeated labels.
uint sourceSlot(uint valid, uint index) {
    uint slot = index;
    [branch] if ((valid & (valid + 1u)) != 0) {
        [loop] for (uint k = 0; k < index && k < WF_CAPACITY; ++k)
            valid &= valid - 1u;
        slot = firstbitlow(valid);
    }
    return slot;
}

ParticleTarget readTarget(ParticlePanel panel, uint index) {
    uint slot = sourceSlot(panel.valid, index);
    ParticleTarget t;
    t.id = guideLabel(slot);
    if (t.id > 172 || !widths[min(t.id, 172u)]) discard;
    // Positions are local, with no sentinel offset. (0,0) is a real target.
    int2 destination = pairOf(bins[0].words[WF_POINTS + slot]);
    int2 origin = pairOf(bins[0].words[WF_ORIGIN]);
    int2 hero = pairOf(bins[0].words[WF_POSITION]);
    t.offset = destination + origin - hero;
    t.approximate = (panel.approx & (1u << slot)) != 0;
    return t;
}
