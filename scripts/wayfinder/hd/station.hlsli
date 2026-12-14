#include "packet.hlsli"
#include "receiver.hlsli"

cbuffer Frame : register(b3) { float4 camera[13]; }

uint encodeWord(uint valid, uint slot, int2 hero) {
    uint enabled = 0u - ((valid >> slot) & 1u);
    int2 d = pairOf(bins[0].words[WF_POINTS + slot]) - hero;
    // The largest level is 1200 subtiles. Never wrap a malformed offset.
    if (enabled && (any(d < -2048) || any(d > 2047))) discard;
    return enabled & (uint(d.x + 2048) | (uint(d.y + 2048) << 12));
}

// Keep low and high banks separate. In an interleaved unrolled loop FXC
// reused the previous high slot's predicate for the next low slot.
uint4 encodeBank(uint valid, uint first, int2 hero) {
    uint4 raw = uint4(bins[0].words[WF_POINTS + first], bins[0].words[WF_POINTS + first + 1],
                      bins[0].words[WF_POINTS + first + 2], bins[0].words[WF_POINTS + first + 3]);
    uint4 enabled = 0u - ((valid >> (first + uint4(0,1,2,3))) & 1u);
    int4 dx = int4(raw & 65535) - hero.x + 2048;
    int4 dy = int4(raw >> 16) - hero.y + 2048;
    uint4 x = uint4(dx) & enabled, y = uint4(dy) & enabled;
    if (any((x | y) > 4095)) discard;
    return x | (y << 12);
}

float4 station(float2 q) {
    uint area, valid, approx;
    if (!readGuide(area, valid, approx)) discard;
    uint row = uint(q.y);
    if (row >= 2 && !(valid & 248)) discard;
    uint i = (row >> 1) * 120 + (uint(q.x) >> 1) * 4 + (row & 1) * 2 + (uint(q.x) & 1);
    uint meta = area | (valid << 8) | (approx << 16) | (bins[0].words[WF_FRACTION] << 24);
    uint bit;
    [branch] if (i >= 16 && i < 48) bit = meta >> (i - 16);
    else if (i < 4) bit = 9u >> i;
    else {
        int2 hero = pairOf(bins[0].words[WF_FILTERED]) - pairOf(bins[0].words[WF_ORIGIN]);
        [branch] if (i >= 48) {
            bit = encodeWord(valid, (i - 48) / 24, hero) >> ((i - 48) % 24);
        } else {
            uint4 a = encodeBank(valid, 0, hero), b = encodeBank(valid, 4, hero);
            bit = checksum12(meta, a, b) >> (i - 4);
        }
    }
    return float4((bit & 1) ? float3(1, .8125, .0625) : float3(.0625, .8125, 1), 1);
}
