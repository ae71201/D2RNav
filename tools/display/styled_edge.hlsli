// Reuse the release projection and overlap solver. Custom widths or filters
// invalidate the stock tile masks. Recompute from the same guide in Resolve.
#define NAV_BUILDER 1
#define NAV_CUSTOM_WIDTHS 1
#include "geometry.hlsli"

float4 paintEdge(float4 scene,float2 r,float2 q,float2 direction,
                 bool pin,Target t,float scale) {
    float4 result=0;
    float3 tint=tintFor(t.id,t.arrived);
#if TEXT_ON
    if(onPaper(r,float2(.5*labelWidth(t.id)+6.,15.)))
        result=caption(t.id,r,tint);
#endif
#if MARKER_ON
    if(all(abs(q)<=reach)){
        q/=magnify;
#if ARROW == 0 && GROUND == 0
        float2 dir=direction*rsqrt(max(dot(direction,direction),.0001));
        float x=dot(q,dir)/ARROW_SIZE,y=abs(dot(q,float2(-dir.y,dir.x)))/ARROW_SIZE;
        float sd=pin?STROKE*.5-abs(abs(q.x)+abs(q.y)-7.*MARK_SIZE):
                  min(.51*(10.5-x)-y,x+2.1+y*.86)*ARROW_SIZE;
#if HOLLOW
        if(t.approximate)sd=min(sd,pin?abs(q.x)-1.6:max(y-.51*(6.-x),-x-.75-y*.86)*ARROW_SIZE);
#endif
        float slope=clamp((pin?.96:1.20)*scale,1.,2.2);
        float a=saturate(.5+(sd+.05)*slope);
        float glyph=lerp(a,a*a*(3.-2.*a),.30)*MARK_ALPHA;
#else
        float glyph=marker(q,direction,pin,t.approximate)*MARK_ALPHA;
#endif
        result=float4(tint*glyph,glyph);
    }
#endif
    return result;
}
#include "resolve_cache.hlsli"

void centralEdge(float2 local,float2 size,out float4 result){
    result=muEdge(0,local,size);
}
