// Preserve slot identity, including sparse masks and repeated destination IDs.
struct Guide {
    uint area, valid, approx;
    int2 hero;
    float2 fine;
};

float2 targetOffset(Guide g, uint slot) {
    float2 v = float2(pairOf(bins[0].words[WF_POINTS + slot]) - g.hero) - g.fine;
    // Aim at the HD tower opening. Keep the original logical warp point.
    if (g.area == 6 && slot == 0) v += float2(.75, -4.);
    return v;
}
