// One native transparent resolve draw. Compile with exactly one layout.
#define NAV_PANEL 1
#define NAV_EDGE 2
#if NAV_STYLE != NAV_PANEL && NAV_STYLE != NAV_EDGE
#error Select a layout with NAV_STYLE
#endif

#include "receiver.hlsli"
#include "display.hlsli"

Texture2D<float4> opaque : register(t10);
Texture2D<float4> accum : register(t11);
Texture2D<float4> trans : register(t12);
Texture2D<float4> additive : register(t13);
SamplerState nearest : register(s0);
cbuffer Frame : register(b3) { float4 camera[24]; }

#include "target.hlsli"
#include "projection.hlsli"
#include "drawing.hlsli"
#if NAV_STYLE == NAV_PANEL
#include "panel.hlsli"
#else
#include "edge.hlsli"
#include "resolve_cache.hlsli"

float4 edgeLayer(float4 background, bool hasView, float2 local, float2 inv) {
    float4 layer = background;
    [branch] if (hasView) {
        float2 pixels = round(1. / inv);
        [branch] if (all(pixels >= float2(640,480)) && all(local >= 0) && all(local < pixels))
            layer = muEdge(background, local, pixels);
    }
    return layer;
}
#endif

// All layouts participate in the same weighted layer, before additive light.
void blendPanel(inout float4 sum, inout float4 reveal, float4 panel) {
    [branch] if (panel.a > 0) {
        sum = f16tof32(f32tof16(sum + panel * 7.));
        reveal.a = round(saturate(reveal.a * (1-panel.a)) * 255.) / 255.;
    }
}

float4 main(float4 pixel : SV_Position, float2 uv : TEXCOORD0) : SV_Target {
    float4 sum = accum.Sample(nearest, uv);
    float4 reveal = trans.Sample(nearest, uv);
    float3 base = opaque.Sample(nearest, uv).rgb;
    float3 extra = additive.Sample(nearest, uv).rgb;
    float2 inv = camera[1].zw;
    bool hasView = all(inv > 0) && all(inv < .01);
    float2 local = pixel.xy - camera[2].xy;

#if NAV_STYLE == NAV_PANEL
#ifdef NAV_PANEL_FEET
    // Shift by a quarter viewport before normalization to preserve pixel coverage.
    if (hasView) local.y -= round(1. / inv.y) * .25;
    uv.y -= .25;
#endif
    float2 screen = hasView ? local * inv : uv;
    float2 p = (screen - float2(.5,.347)) * float2(1920,1080);
    [branch] if (abs(p.x) <= panelRadius && p.y >= -100 && p.y <= 32) {
        blendPanel(sum, reveal, drawPanel(p));
    }
#else
    blendPanel(sum, reveal, edgeLayer(0, hasView, local, inv));
#endif
    float3 lit = sum.a > 0 ? lerp(sum.rgb / sum.a * reveal.rgb, base, saturate(reveal.a)) : base;
    lit += extra;
    return float4(lit, 0);
}
