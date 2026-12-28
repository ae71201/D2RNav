static const float paperAlpha = 0.7200;

float3 accentFor(Target t, bool arrived) {
    return arrived ? float3(.09, .83, .46) :
           t.id == WAYPOINT_ID ? float3(.65, .58, 1.) :
           isGoal(t.id) ? float3(1, .77, .25) : float3(.52, .87, 1);
}

float4 panelInk(float3 tint, float glyph) {
    return float4(tint * glyph, paperAlpha + glyph * (1. - paperAlpha));
}

#include "widths.hlsli"

static const uint PIN_BIT=1024;
#if MAP_MODE
// placement_grid reserves halfWidth+20 beside an arrow and up to 29
// vertically. Retain that clearance when the physical quad rounds down.
static const float2 captionSpan=float2(.5*ADAPTIVE_MAX_WIDTH+7.,15.);
static const float2 captionGap=captionSpan+float2(20.,14.);
// The producer bins unscaled plates. When a map step makes them larger
// in local units, include neighbouring cells before rejecting a pixel.
uint mapCaptionMask(uint base,float2 delta,float2 bounds,float2 inkRatio){
    float2 cells=float2(64.,36.);
    float2 p=(.5+.5*delta/bounds)*cells;
    uint2 cell=uint2(clamp(p,0.,cells-1.));
    uint mx=p3NByte(base+cell.x/4u,cell.x&3u);
    uint my=p3NByte(base+16u+cell.y/4u,cell.y&3u);
    [branch]if(any(inkRatio>1.0001)){
        float2 extra=max(0.,inkRatio-1.)*(captionSpan+captionGap);
        float2 pad=extra*.5*cells/bounds;
        uint2 lo=uint2(clamp(p-pad,0.,cells-1.));
        uint2 hi=uint2(clamp(p+pad,0.,cells-1.));
        [loop]for(uint x=lo.x;x<=hi.x;++x)if(x!=cell.x)mx|=p3NByte(base+x/4u,x&3u);
        [loop]for(uint y=lo.y;y<=hi.y;++y)if(y!=cell.y)my|=p3NByte(base+16u+y/4u,y&3u);
    }
    return mx&my;
}
#endif
