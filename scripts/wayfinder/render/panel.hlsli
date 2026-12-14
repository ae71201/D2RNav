// The source mask can have holes. Compact by rank without merging duplicate IDs.
uint panelSlot(uint valid, uint index) {
    uint slot = index;
    [branch] if ((valid & (valid + 1u)) != 0) {
        [loop] for (uint k = 0; k < index && k < WF_CAPACITY; ++k) valid &= valid - 1u;
        slot = firstbitlow(valid);
    }
    return slot;
}

float4 drawPanel(float2 p) {
    Guide g;
    if (!loadGuide(g)) return 0;
    uint lv = g.area;
    if (lv == 1 || lv == 40 || lv == 75 || lv == 103 || lv == 109) return 0;
    uint n = countbits(g.valid);
    uint rows = (n + 1) / 2;
    float y0 = rows <= 1 ? 0 : -17. - 34. * (rows - 2);
    int row = int(floor((p.y - y0 + 17) / 34));
    if (uint(row) >= rows) return 0;
    bool solo = uint(row * 2 + 1) == n;
    uint index = uint(row * 2) + uint(!solo && p.x >= 0);
    float2 q = p - float2(solo ? 0 : (p.x < 0 ? -60 : 60), y0 + 34 * row);
    float2 edge = abs(q);
    float cut = max(max(edge.x - 58., edge.y - 15.), (edge.x + edge.y - 69.) * .707);
    if (cut >= 0) return 0;

    Target t;
    if (!readTarget(g, panelSlot(g.valid, index), t)) return 0;
    if (!widths[min(t.id,172u)]) return 0;
    float glyph;
    [branch] if (q.x < -30) {
        // The fixed panel still needs a bearing outside the six-subtile radius.
        // Keep the four-subtile arrival color shared with the edge layout.
        bool diamond = !t.approximate && dot(t.offset, t.offset) <= 36.;
        float sd = markerDistance(q + float2(43, 0), isometric(t.offset), diamond, t.approximate);
        glyph = saturate(.55 + sd);
    } else {
        glyph = textCoverage(t.id, q - float2(14, 0));
    }
    return panelInk(accentFor(t, t.arrived), glyph);
}
