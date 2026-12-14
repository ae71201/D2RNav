#include "atlas.hlsli"
#include "display.hlsli"

struct ParticleTarget {
    uint id;
    int2 offset;
    bool approximate;
};

#ifdef T3_REPLAY
#include "legacy_t3.hlsli"
#else
#include "guide.hlsli"
#endif

cbuffer Frame : register(b3) { float4 camera[13]; }

#ifdef T5
#define PanelPixel float4
// Match HD's YaHei typeface but rasterize at the particle buffer resolution.
// Near 720p, each compact glyph pixel maps directly to a scene pixel.
float ink(uint label, float2 pos) {
    uint n = widths[label];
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
}
#else
#define PanelPixel float3
float ink(uint label, float2 pos) {
    uint n = widths[label];
    uint2 p = uint2(int2(floor(pos + float2(n * 10, 10))));
    if (p.y >= 20 || p.x >= n * 20) return 0;
    uint idx = p.x / 20 + ((4 - n) / 2);
    uint c = (wordsById[label] >> (idx * 8)) & 255;
    uint4 bits = glyphs[c * 10 + (p.y >> 1)];
    uint2 row = (p.y & 1) ? bits.zw : bits.xy;
    uint x = p.x % 20;
    return (((x < 16 ? row.x : row.y) >> (2 * (x & 15))) & 3) / 3.;
}
#endif

PanelPixel fieldPanel(float2 p, ParticlePanel panel) {
    uint n = panel.count;
    uint rows = (n + 1) / 2;
    float y0 = rows <= 1 ? 0 : -17. - 34. * (rows - 2);
    int row = int(floor((p.y - y0 + 17) / 34));
    if (uint(row) >= rows) discard;
    bool solo = uint(row * 2 + 1) == n;
    uint index = uint(row * 2) + uint(!solo && p.x >= 0);
    float2 q = p - float2(solo ? 0 : (p.x < 0 ? -60 : 60), y0 + 34 * row);
    float2 edge = abs(q);
    float cut = max(max(edge.x - 58., edge.y - 15.), (edge.x + edge.y - 69.) * .707);
    if (cut >= 0) discard;

    ParticleTarget t = readTarget(panel, index);
    int2 off = t.offset;
    bool here = isArrived(float2(off), t.approximate);
    bool goal = isGoal(t.id);
#ifdef T5
    float3 accent = here ? float3(.09, .83, .46) :
                    goal ? float3(1, .77, .25) : float3(.52, .87, 1);
    float glyph;
#else
    float3 accent = here ? float3(.09, .83, .46) :
                    goal ? float3(.94, .54, .065) : float3(.10, .60, .88);
    float3 paper = float3(.005, .010, .018) + accent * (.008 + .016 * saturate(.5 - q.y / 30.));
    if (cut > -1.1) paper += accent * .16;
    if (abs(q.x + 29.5) < .62 && edge.y <= 8) paper += accent * .14;
    float3 rgb;
#endif
    [branch] if (q.x < -30) {
        float2 d = float2(off.x - off.y, .5 * (off.x + off.y));
        float2 dir = d * rsqrt(max(dot(d, d), .0001));
        float2 z = q + float2(43, 0);
        float x = dot(z, dir), y = abs(dot(z, float2(-dir.y, dir.x)));
        float sdf = here ? abs(abs(z.x) + abs(z.y) - 7) - 1.65 :
                    max(y - .51 * (10.5 - x), -x - 2.1 - y * .86);
        if (t.approximate) sdf = max(sdf, min(.51 * (6 - x) - y, x + .75 + y * .86));
#ifdef T5
        glyph = saturate(.55 - sdf);
    } else {
        glyph = ink(t.id, q - float2(14, 0));
    }
    // Opaque ink over 72% black, expressed as premultiplied RGBA.
    return float4(accent * glyph, .72 + glyph * .28);
#else
        rgb = lerp(paper, accent, saturate(.55 - sdf));
    } else {
        float a = ink(t.id, q - float2(14, 0));
        float3 text = lerp(accent, float3(.86, .91, .99), goal ? .39 : .59);
        rgb = lerp(paper, text, a);
    }
    return rgb;
#endif
}

PanelPixel station(float2 p) {
    ParticlePanel panel = readPanel();
    uint lv = panel.area;
    PanelPixel rgb = 0;
    [branch] if (panel.count && lv > 1 && lv <= 136 && lv != 40 && lv != 75 && lv != 103 && lv != 109)
        rgb = fieldPanel(p, panel);
    else discard;
    return rgb;
}
