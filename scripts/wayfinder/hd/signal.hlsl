Texture2D<float4> mask : register(t13);
SamplerState smp : register(s8);
struct In { float4 pos : SV_Position; };
struct Out {
    float4 col : SV_Target0;
#ifdef TWO
    float4 cover : SV_Target1;
#endif
};
#ifndef HIDE
#include "station.hlsli"
#endif

bool tag(float2 uv, float value) {
    return abs(mask.SampleLevel(smp, uv, 0).a * 255 - value) < .25;
}

Out main(In v) {
    Out o = (Out)0;
    [branch] if (tag(float2(.125, .125), 37)) {
        [branch] if (tag(float2(.875, .125), 149) && tag(float2(.125, .875), 223)) {
#ifdef HIDE
            discard;
#else
            float2 uv = (v.pos.xy - camera[2].xy) * camera[1].zw;
            bool narrow = abs(camera[1].z) > 1./499.5;
            float2 q = (uv * float2(1920, 1080) - float2(narrow ? 780 : 834, 0))
                       / float2(narrow ? 6. : 4.2, 4.5);
            [branch] if (any(q < 0) || any(q >= float2(60, 4))) {
                discard;
                return o;
            }
            if (!tag(float2(.875, .875), 71)) discard;
            o.col = station(q);
#ifdef TWO
            o.cover = 1;
#else
            o.col.a = 0;
#endif
            return o;
#endif
        }
    }
    o.col = 12345.625;
#ifdef TWO
    o.cover = 12345.625;
#endif
    return o;
}
