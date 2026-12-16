#include "widths.hlsli"
#include "geometry.hlsli"

float4 paintEdge(float4 scene, float2 r, float2 q, float2 direction,
                 bool onGround, Target t, float scale) {
    uint run = runInfo(t.id);
    if (!run) return 0;
    float3 tint = accentFor(t, onGround && t.arrived);
    float2 e=abs(r);
    float hw=.5*labelWidth(t.id)+6.;
    [branch] if(e.x<hw && e.y<15. && e.x+e.y<hw+11.)
        return panelInk(tint,textCoverage(t.id,r));
    if(any(abs(q)>reach))return 0.; // Rounded cache box beyond the cut corner.
    q /= magnify;
    float sd = markerDistance(q, direction, onGround, !onGround && t.approximate);
    // Edge distinguishes estimated ground points with a split diamond.
    if (onGround && t.approximate) sd = min(sd, abs(q.x) - 1.6);
    // Same 50% contour and bearing. Bound the antialias transition
    // in scene pixels, with a milder slope for diagonal diamond edges.
    float slope = clamp((onGround ? .96 : 1.20) * scale, 1., 2.2);
    float a = saturate(.5 + (sd + .05) * slope);
    float glyph = lerp(a, a*a*(3.-2.*a), .30);
    return float4(tint * glyph, glyph);
}
