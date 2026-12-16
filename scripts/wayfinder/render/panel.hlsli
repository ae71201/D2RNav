// Allow 28 design pixels for the marker and a 6px rim on each side of
// the text. A centred row contains at most two cells with a 4px gutter.
static const float panelRadius = ADAPTIVE_MAX_WIDTH + 42.;

float4 drawPanel(float2 p) {
    Guide g;
    if (!loadGuide(g)) return 0;
    uint lv = g.area;
    if (lv == 1 || lv == 40 || lv == 75 || lv == 103 || lv == 109) return 0;
#if defined(NAV_BUILDER) && HIDE_TARGETS
    uint todo=g.valid;
    [loop]while(todo){
        uint i=firstbitlow(todo);todo&=todo-1;
        if(targetHidden(guideLabel(i)))g.valid&=~(1u<<i);
    }
    if(!g.valid)return 0;
#endif
    uint n = countbits(g.valid);
    uint rows = (n + 1) / 2;
    float y0 = rows <= 1 ? 0 : -17. - 34. * (rows - 2);
    int row = int(floor((p.y - y0 + 17) / 34));
    if (uint(row) >= rows) return 0;
    float dy = p.y - (y0 + 34 * row);
    if (abs(dy) >= 15.) return 0;

    // Skip holes in the source mask, preserving repeated target IDs.
    uint bits = g.valid;
    [loop] for (uint i = 0; i < uint(row * 2); ++i) bits &= bits - 1;
    uint slot = firstbitlow(bits);
    float halfWidth = .5 * labelWidth(min(guideLabel(slot), 172u)) + 20.;
    float centre = 0.;
    bits &= bits - 1;
    if (bits) {
        uint second = firstbitlow(bits);
        float other = .5 * labelWidth(min(guideLabel(second), 172u)) + 20.;
        bool right = p.x >= halfWidth - other;
        centre = right ? halfWidth + 2. : -other - 2.;
        if (right) {
            slot = second;
            halfWidth = other;
        }
    }
    float2 q = float2(p.x - centre, dy);
    float2 edge = abs(q);
    if (edge.x >= halfWidth || edge.x + edge.y >= halfWidth + 11.) return 0;

    Target t;
    if (halfWidth <= 20. || !readTarget(g, slot, t)) return 0;
    float glyph;
    [branch] if (q.x + halfWidth < 28.) {
        // The fixed panel still needs a bearing outside the six-subtile radius.
        // Keep the four-subtile arrival color shared with the edge layout.
        bool diamond = !t.approximate && dot(t.offset, t.offset) <= 36.;
        float sd = markerDistance(q + float2(halfWidth - 15., 0), isometric(t.offset), diamond, t.approximate);
        glyph = saturate(.55 + sd);
    } else {
        glyph = textCoverage(t.id, q - float2(14, 0));
    }
    return panelInk(accentFor(t, t.arrived), glyph);
}
