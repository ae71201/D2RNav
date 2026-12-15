#include "font.hlsli"

#if NAV_STYLE == NAV_PANEL
static const float paperAlpha = .72;
#endif

float3 accentFor(Target t, bool arrived) {
    return arrived ? float3(.09, .83, .46) :
           t.id == WAYPOINT_ID ? float3(.65, .58, 1.) :
           isGoal(t.id) ? float3(1, .77, .25) : float3(.52, .87, 1);
}

// Positive distance inside the marker. Preserve each preset's silhouette.
float markerDistance(float2 q, float2 direction, bool diamond, bool approximate) {
    float ring = abs(abs(q.x) + abs(q.y));
    float2 dir = direction * rsqrt(max(dot(direction, direction), .0001));
#if NAV_STYLE == NAV_PANEL
    // Zero bearing must not collapse the hollow marker for an estimate.
    if (approximate && all(direction == 0)) dir = float2(0, -1);
#endif
    float x = dot(q, dir), y = abs(dot(q, float2(-dir.y, dir.x)));
    float sdf = diamond ? abs(ring - 7) - 1.65 :
                max(y - .51 * (10.5 - x), -x - 2.1 - y * .86);
    if (approximate) sdf = max(sdf, min(.51 * (6 - x) - y, x + .75 + y * .86));
    return -sdf;
}

float4 panelInk(float3 tint, float glyph) {
#if NAV_STYLE == NAV_EDGE
    glyph = saturate(glyph * 1.25);
    return float4(tint * 1.30 * glyph, .90 + glyph * .10);
#else
    return float4(tint * glyph, paperAlpha + glyph * (1. - paperAlpha));
#endif
}
