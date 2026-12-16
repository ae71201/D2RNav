// Runs in the same invocation that publishes the guide, including cache hits.
// In test builds this body is also compiled as a standalone SM5 compute shader.
#include "cache.hlsli"
#include "projection.hlsli"
#include "display.hlsli"
#include "geometry.hlsli"
#include "offset.hlsli"

#ifndef MU_LINKED
groupshared uint4 lookup[41];
#endif
#define MU_PUBLISH
#include "placement.hlsli"

// Each rectangle contributes one bit to each covered column and row. At a
// tile, column & row exactly recovers the set of intersecting rectangles.
// Four bytes share a uint. The layout and complete 64x36 grid take 84 words.
void muSpan(uint start, uint lo, uint hi, uint bit) {
    [loop] for(uint k=lo>>2;k<=(hi>>2);++k) {
        uint left=k==(lo>>2)?(lo&3)*8:0;
        uint right=k==(hi>>2)?(3-(hi&3))*8:0;
        lookup[16+start+k].x|=(bit*0x01010101u)&(0xffffffffu<<left)&(0xffffffffu>>right);
    }
}

void muLayout() {
    uint b=muBin();
    if(b==0)return;
    bins[b].words[MU_END]=0;
    float2 inv=camera[1].zw;
    if(!all(inv>0)||!all(inv<.01))return;
    float2 pixels=round(1./inv);
    if(any(pixels<float2(640,360))||any(pixels>65535))return;

    Guide g=(Guide)0;
    g.area=bins[0].words[WF_AREA];
    uint flags=bins[0].words[WF_FLAGS];
    g.valid=(flags>>8)&255;g.approx=(flags>>16)&255;
    if(g.area<1||g.area>136||!g.valid||(g.approx&~g.valid))return;
    uint fraction=bins[0].words[WF_FRACTION];
    g.valid&=~(fraction>>8);
    if(!g.valid)return;
    uint code=fraction&255;
    g.fine=float2(int(code<<28)>>28,int(code<<24)>>28)/16.;
    g.hero=pairOf(bins[0].words[WF_FILTERED])-pairOf(bins[0].words[WF_ORIGIN]);

    float2 size=pixels/(pixels.y/1080.);
    float2 origin=.5*size+float2(2.,-8.);
    uint n=placeTargets(g,size);
    [unroll]for(uint k=0;k<25;k++)lookup[16+k].x=0;
    [loop]for(uint j=0;j<n;j++) {
        float2 mark=origin+asfloat(lookup[j].xy);
        float2 lab=origin+asfloat(lookup[8+j].xy);
        float2 bounds=float2(asfloat(lookup[8+j].z),reserveHeight(lookup[8+j].w&255u));
        float2 rectLo=min(mark-reach,lab-bounds);
        float2 rectHi=max(mark+reach,lab+bounds);
        uint at=MU_RECORD+j*7;
        bins[b].words[at]=lookup[8+j].w;
        bins[b].words[at+1]=asuint(mark.x);bins[b].words[at+2]=asuint(mark.y);
        bins[b].words[at+3]=asuint(lab.x);bins[b].words[at+4]=asuint(lab.y);
        bins[b].words[at+5]=lookup[j].z;bins[b].words[at+6]=lookup[j].w;
        uint2 tileLo=min(uint2(saturate((rectLo-1.)/size)*MU_GRID),MU_GRID-1);
        uint2 tileHi=min(uint2(saturate((rectHi+1.)/size)*MU_GRID),MU_GRID-1);
        muSpan(0,tileLo.x,tileHi.x,1u<<j);
        muSpan(16,tileLo.y,tileHi.y,1u<<j);
    }
    [unroll]for(uint w=0;w<25;w++)bins[b].words[MU_START+w]=lookup[16+w].x;
    bins[b].words[MU_VIEW]=muView(pixels);
    bins[b].words[MU_KEY]=muKey();
    bins[b].words[MU_END]=MU_MAGIC;
}
