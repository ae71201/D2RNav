Texture2D<float4> mask : register(t13);
SamplerState smp : register(s8);

struct In { float4 pos : SV_POSITION; };
struct Out {
    float4 col : SV_Target0;
#ifdef TWO
    float4 cover : SV_Target1;
#endif
};

#ifndef HIDE
#include "station.hlsli"
#endif

bool tag(float2 uv, float expected) {
    return abs(mask.SampleLevel(smp, uv, 0).a * 255 - expected) < .25;
}

Out main(In v) {
    Out o = (Out)0;
    // The test is uniform for the whole billboard. Ordinary textures only
    // need one sample unless their first byte matches the particle tag.
    [branch] if (tag(float2(.125, .125), 37)) {
        [branch] if (tag(float2(.875, .125), 149) && tag(float2(.125, .875), 223)) {
#ifdef HIDE
            discard;
#else
            float2 uv = (v.pos.xy - camera[2].xy) * camera[1].zw;
            float2 p = (uv - float2(.5, .347)) * float2(1920, 1080);
            // All four target rows fit in these bounds. Exclude the rest of the
            // billboard before the fourth sample or any structured reads.
            [branch] if (abs(p.x) > 120 || p.y > 32 || p.y < -99) {
                discard;
                return o;
            }
            if (!tag(float2(.875, .875), 71)) discard;
            PanelPixel rgb = station(p);
#ifdef T5
#ifdef TWO
            // Native type 3 accumulates weighted premultiplied light and
            // opacity. The second target multiplies residual transmittance.
            o.col = rgb * 7.;
            o.cover = float4(1, 1, 1, rgb.a);
#else
            // Single-target permutations are additive. Zero background energy
            // keeps them neutral; adding black cannot darken the scene here.
            o.col = float4(rgb.rgb, 0);
#endif
#else
#ifdef TWO
            o.col = float4(rgb * 1.15, 1);
            o.cover = 1;
#else
            o.col = float4(rgb, 0);
#endif
#endif
            return o;
#endif
        }
    }
    // T3's packer replaces this sentinel with the original shader body.
    o.col = 12345.625;
#ifdef TWO
    o.cover = 12345.625;
#endif
    return o;
}
