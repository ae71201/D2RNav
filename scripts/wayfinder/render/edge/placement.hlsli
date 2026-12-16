// One implementation of the centre layout. Normally executed only by the
// publishing compute lane. The Resolve fallback is mutually exclusive with
// a valid cache, just like release 2.1.0.
#ifdef MU_PUBLISH
#define WORKSPACE lookup
#else
#define WORKSPACE fallbackScratch
#endif
#ifdef MU_PUBLISH
#include "widths.hlsli"
#endif
static const uint PIN_BIT = 1024;
#ifdef MU_PUBLISH
uint placeTargets(Guide g, float2 size) {
#else
uint placeTargets(Guide g, float2 size, out uint4 fallbackScratch[16]) {
    [unroll]for(uint z=0;z<16;++z)fallbackScratch[z]=0;
#endif
    float2 limit=min(float2(.24,.255)*size-16.,float2(428.,253.));
#ifdef NAV_BUILDER
    limit*=EDGE_RANGE;
#endif
    uint pending=g.valid, n=0;
    [loop]while(pending) {
        uint slot=firstbitlow(pending);
        pending&=pending-1;
        uint id=(bins[0].words[WF_IDS+(slot>>2)]>>(8*(slot&3)))&255;
        float2 v=targetOffset(g,slot);
        if(!id || id>=173 || any(abs(v)>2049.))continue;
#if defined(NAV_BUILDER) && HIDE_TARGETS
        if(targetHidden(id))continue;
#endif
#if defined(NAV_BUILDER) && HIDE_ARRIVED
        if(isArrived(v,((g.approx>>slot)&1)!=0))continue;
#endif
        float2 d=isometric(v)*3.2;
        float2 dir=d*rsqrt(max(.000001,dot(d,d)));
        float ratio=max(abs(d.x)/limit.x,abs(d.y)/limit.y);
        bool pin=ratio<=1.;
        float2 m=d/max(1.,ratio);
        if(!pin && n) {
            uint blocked=0;
            [loop]for(uint k=0;k<n;++k) {
                float2 e=m-asfloat(WORKSPACE[k].xy);
                int l=clamp(int(floor(dot(e,dir)/22.)),0,7);
                e-=l*22.*dir;
                if(dot(e,e)<441.)blocked|=1u<<l;
                e-=22.*dir;
                if(dot(e,e)<441.)blocked|=2u<<l;
            }
            float retreat=22.*min(n,uint(firstbitlow(~blocked)));
            m-=dir*min(retreat,max(0.,length(m)-24.));
        }
        bool approx=((g.approx>>slot)&1)!=0;
        uint bits=id|(uint(approx)<<8)|(uint(isArrived(v,approx))<<9)|(uint(pin)<<10);
        WORKSPACE[n]=asuint(float4(m,d));
        WORKSPACE[8+n]=uint4(0,0,asuint(reserveWidth(id)),bits);
        ++n;
    }

    // Same anchor and inward offsets as the direct version. The original
    // clearance now accounts for both row counts.

    [loop]for(uint i=0;i<n;++i) {
        float2 m=asfloat(WORKSPACE[i].xy);
        bool pin=(WORKSPACE[8+i].w&PIN_BIT)!=0;
        float halfW=asfloat(WORKSPACE[8+i].z);
        float halfH=reserveHeight(WORKSPACE[8+i].w&255u);
        float2 safe=limit-float2(halfW+2.,halfH+2.);
        float2 centre;
        bool sideEdge=abs(m.x)*limit.y>=abs(m.y)*limit.x;
        if(pin) {
            float side=m.x>0.?-1.:1.;
            float slide=saturate((halfH+34.-limit.y-m.y)/20.);
            centre=m+float2(side*slide*(halfW+16.),-halfH-10.);
        } else {
            float2 edge=m/max(.001,max(abs(m.x)/limit.x,abs(m.y)/limit.y));
            float2 offset=float2(halfW+20.,halfH+14.);
            centre=m-sign(m)*offset*saturate(1.-(limit-abs(edge))/(offset+8.));
            float2 axis=sideEdge?float2(sign(m.x),0):float2(0,sign(m.y));
            float2 guard=sideEdge?float2(110.,46.):float2(68.,halfW+24.);
            float inset=0.;
            [loop]for(uint k=0;k<n;k++)if((WORKSPACE[8+k].w&PIN_BIT)==0) {
                float2 sep=m-asfloat(WORKSPACE[k].xy);
                float depth=dot(sep,axis);
                float tangent=abs(dot(sep,axis.yx));
                if(depth<guard.x)inset=max(inset,depth*saturate((guard.y-tangent)/12.));
            }
            centre-=axis*inset;
        }
        centre=clamp(centre,-safe,safe);
#ifdef MU_LINKED
        [loop]for(uint j=0;j<i;++j) {
#else
        [unroll]for(uint j=0;j<WF_CAPACITY;++j)if(j<i) {
#endif
            float3 prior=asfloat(WORKSPACE[8+j].xyz);
            float2 delta=centre-prior.xy;
            float2 margin=float2(halfW+prior.z+4.,halfH+reserveHeight(WORKSPACE[8+j].w&255u)+2.);
            if(all(abs(delta)<margin)) {
                bool vertical=!pin || abs(delta.x)<abs(delta.y);
                float2 dir=float2(delta.x>=0.?1.:-1.,delta.y>=0.?1.:-1.);
                if(!pin && !sideEdge)dir.y=-sign(m.y);
                float2 moved=prior.xy+dir*margin;
                if(abs(moved.y)>safe.y)vertical=false;
                if(abs(moved.x)>safe.x)vertical=true;
                centre=clamp(vertical?float2(centre.x,moved.y):float2(moved.x,centre.y),-safe,safe);
            }
        }
        float2 room=float2(284.-halfW,118.);
        WORKSPACE[8+i].xy=asuint(m+clamp(centre-m,-room,room));
    }
    // Final label-only pass. Do not write to the marker or direction words.
    // Try the original label first. When covered, look for an open row in
    // the same column, then the columns beside the marker.
    [loop]for(uint item=0;item<n;item++) {
        float2 anchor=asfloat(WORKSPACE[item].xy);
        float3 desired=asfloat(WORKSPACE[8+item].xyz);
        float2 bound=limit-float2(desired.z+2.,17.);
        float2 best=desired.xy;
        float cost=1.e9;
        [loop]for(uint col=0;col<7;col++) {
            float x=desired.x;
            if(col>0) x=clamp(anchor.x+(col%2?1.:-1.)*(desired.z+21.+float((col-1)/2)*74.),-bound.x,bound.x);
            float dist=x-desired.x;
            if(dist*dist>=cost)continue;
            // Up to 15 rows, each at least 36 design pixels apart. Any
            // individual obstacle forbids at most two adjacent rows.
            float top=desired.y-7.*36.;
            int lo=clamp(int(ceil((-bound.y-top)/36.)),0,14);
            int hi=clamp(int(floor((bound.y-top)/36.)),0,14);
            uint freeRows=((2u<<hi)-1u)&(0x7fffu<<lo);
            [loop]for(uint obs=0;obs<n+item;obs++){
                bool text=obs>=n;
                uint index=text?obs-n:obs;
                float2 pos=asfloat(WORKSPACE[(text?8:0)+index].xy);
                float radius=(WORKSPACE[8+index].w&PIN_BIT)?10.:(index==item?13.5:18.);
                float margin=text?asfloat(WORKSPACE[8+index].z)+3.:radius;
                if(abs(pos.x-x)<desired.z+margin){
                    float gap=text?32.:14.75+radius;
                    int row=clamp(int(floor((pos.y-top)/36.)),-1,14);
                    float y=top+row*36.;
                    if(row>=0 && abs(y-pos.y)<gap)freeRows&=~(1u<<max(0,row));
                    if(abs(y+36.-pos.y)<gap)freeRows&=~(1u<<(row+1));
                }
            }
            if(freeRows){
                int before=firstbithigh(freeRows&255u);
                int after=firstbitlow(freeRows&0x7f80u);
                int chosen=before<0?after:(after<0||7-before<=after-7?before:after);
                float dy=(chosen-7)*36.;
                float score=dist*dist+dy*dy;
                if(score<cost){cost=score;best=float2(x,desired.y+dy);}
                if(score==0.)break;
            }
        }
        WORKSPACE[8+item].xy=asuint(best);
    }

    return n;
}
#undef WORKSPACE
