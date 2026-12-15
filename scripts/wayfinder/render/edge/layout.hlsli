// Runs in the same invocation that publishes the guide, including cache hits.
// In test builds this body is also compiled as a standalone SM5 compute shader.
#include "cache.hlsli"
#include "projection.hlsli"
#include "display.hlsli"
#include "geometry.hlsli"
#include "offset.hlsli"

struct MuMark {
    float2 dir, anchor;
    float along;
    uint side, bits;
};

// The publisher is the only remaining lane. Map and seed data are no
// longer live. Rows 0..15 hold the eight ordered records, 16..40 the
// column/row masks. The standalone layout test has its own workspace.
#ifndef MU_LINKED
groupshared uint4 lookup[41];
#endif
void muSave(uint index, MuMark m) {
    lookup[2*index] = asuint(float4(m.dir,m.anchor));
    lookup[2*index+1] = uint4(asuint(m.along),m.side,m.bits,0);
}
MuMark muLoad(uint index) {
    float4 v=asfloat(lookup[2*index]);
    uint4 info=lookup[2*index+1];
    MuMark m;
    m.dir=v.xy; m.anchor=v.zw;
    m.along=asfloat(info.x); m.side=info.y; m.bits=info.z;
    return m;
}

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
    if(any(pixels<float2(640,480))||any(pixels>65535))return;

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

    float scale=pixels.y/1080.;
    float safe=max(1.,.875/scale);
    // Keep the original reciprocal-height rounding on sub-1080p views.
    float inset=max(26.,(26.*.875*1080.)*(1./pixels.y));
    // Keep the fused small-view clamp separate from the rounded marker inset.
    float margin=labelBounds.x+2.-reach;
    float labelMargin=max(26.+margin,mad(26.*.875*1080.,1./pixels.y,margin));
    float2 size=pixels/scale, pivot=.5*size;
    float right=size.x-inset,bottom=size.y*.817-19.*safe;
    float cut=max(size.y*.285,211.*safe);
    float bevel=right-inset-cut;
    ArrowFrame arrows=arrowFrame(pivot,inset,right,bottom,bevel);
    float2 dx,dz;
    axes(size,dx,dz);
    float2 lo=pivot-inset,hi=float2(right,bottom)-pivot;
    float diag=bevel-pivot.x+pivot.y;
    uint4 sizes=0;
    uint valid=g.valid,n=0;
    [loop] while(valid) {
        uint i=firstbitlow(valid);valid&=valid-1;
        float2 v=targetOffset(g,i);
        if(any(abs(v)>2049.))continue;
#ifdef MU_LINKED
        // MU4's DXBC multiplies X first and adds the Z term. DXC otherwise
        // contracts the opposite pair, moving pixels on exact glyph edges.
        float2 d=mad(dz,v.y,dx*v.x);
#else
        float2 d=dx*v.x+dz*v.y;
#endif
        float2 mark=pivot+d;
        bool approx=((g.approx>>i)&1)!=0;
        MuMark m;
        m.dir=d; m.anchor=mark;
        m.bits=((bins[0].words[WF_IDS+(i>>2)]>>(8*(i&3)))&255)
                |(uint(approx)<<8)|(uint(isArrived(v,approx))<<9);
        m.side=FIELD;m.along=-1.e8;
        if(!(all(mark>=inset)&&mark.x<=min(right,bevel+mark.y)&&mark.y<=bottom)) {
            float tx=d.x>=0?d.x/hi.x:-d.x/lo.x;
            float ty=d.y>=0?d.y/hi.y:-d.y/lo.y;
            float t=max(max(tx,ty),(d.x-d.y)/diag);
            // Preserve the original projection rounding after moving the queue to LDS.
            float2 hit=mad(d,1./t,pivot);
            m.side=hit.y<inset+32.*safe?TOP:hit.y>bottom-32.*safe?BOTTOM:hit.x<pivot.x?LEFT:RIGHT;
            hit=lerp(pivot,hit,arrowRadius);
            m.along=m.side<2?hit.x:hit.y;
            sizes+=uint4(m.side==0,m.side==1,m.side==2,m.side==3);
        }
        // Stable global ordering preserves slot order on the ground and
        // increasing along-coordinate within each lane, including ties.
        uint j=n;
        [loop] while(j>0) {
            MuMark prior=muLoad(j-1);
            if(!(m.along<prior.along))break;
            muSave(j,prior);
            --j;
        }
        muSave(j,m);++n;
    }
    float4 cursor=float4(arrowRange(arrows,TOP).xx,arrowRange(arrows,LEFT).xx);
    uint4 ranks=0;
    uint grounds=0;
    [unroll]for(uint k=0;k<25;k++)lookup[16+k].x=0;
    [loop]for(uint j=0;j<n;j++) {
        MuMark m=muLoad(j);
        float2 mark=m.anchor,lab,rectLo,rectHi;
        uint side=m.side;
        if(side==FIELD) {
            lab=mark+float2(0,mark.y<inset+44.*safe?groundOffset:-groundOffset);
            lab.x=clamp(lab.x,labelMargin,min(size.x-labelMargin,bevel+lab.y-bevelMargin));
            rectLo=min(mark-13.,lab-labelBounds);
            rectHi=max(mark+13.,lab+labelBounds);
            // Ground records sort first. Reuse each consumed queue entry
            // for its bounds without increasing shared memory or bin size.
            lookup[2*j]=asuint(float4(rectLo,rectHi));
            ++grounds;
        } else {
            bool horizontal=side<2;
            float2 range=arrowRange(arrows,side);
            float low=range.x, high=range.y;
            float gap=min(horizontal?spacing.x:spacing.y,(high-low)/max(1.,float(sizes[side])-1.));
            uint remaining=sizes[side]-1-ranks[side];
            float along=clamp(m.along,cursor[side],high-float(remaining)*gap);
            [loop]for(uint k=0;k<grounds;++k){
                float4 box=asfloat(lookup[2*k]);
                float2 block=groundBlock(arrows,side,box.xy,box.zw);
                along=avoidGround(along,block,cursor[side],high,gap,remaining);
            }
            uint4 hitSide=uint4(side==0,side==1,side==2,side==3);
            cursor=lerp(cursor,along+gap,float4(hitSide));ranks+=hitSide;
            placeArrow(arrows,side,along,mark,lab);
            // Keep the whole eligible strip, even its transparent pixels.
            // MU4 gives the first matching item precedence at tight spacing.
            if(horizontal) {
                rectLo=mark-float2(labelBounds.x,strip.y);
                rectHi=mark+float2(labelBounds.x,strip.y);
            } else {
                rectLo=float2(side==LEFT?arrows.lo.x-reach:min(arrows.hi.x,arrows.bevel+along-reach)-rightStrip,along-reach);
                rectHi=float2(side==LEFT?arrows.lo.x+strip.x:arrows.hi.x+reach,along+reach);
            }
        }
        uint at=MU_RECORD+j*7;
        bins[b].words[at]=m.bits|(side<<10);
        bins[b].words[at+1]=asuint(mark.x);bins[b].words[at+2]=asuint(mark.y);
        bins[b].words[at+3]=asuint(lab.x);bins[b].words[at+4]=asuint(lab.y);
        bins[b].words[at+5]=asuint(m.dir.x);bins[b].words[at+6]=asuint(m.dir.y);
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
