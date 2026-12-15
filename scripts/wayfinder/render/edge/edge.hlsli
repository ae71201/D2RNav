#include "geometry.hlsli"

float4 paintEdge(float4 scene, float2 r, float2 q, float2 direction,
                 bool onGround, Target t, float scale) {
    uint run = runInfo(t.id);
    if (!run) return 0;
    float3 tint = accentFor(t, onGround && t.arrived);
    // Keep the original cache footprint and arrow/diamond centres. Wide
    // captions use two centred lines with a glyph-safe break from the atlas.
    float width = float(run >> 15);
    uint split = edgeBreaks[t.id >> 2][t.id & 3];
    float first = split ? float(split & 1023) : width;
    float second = split ? width - float(split >> 10) : 0.;
    float widest = max(first, second);
    float halfW = clamp(ceil(.5 * widest) + 6., 24., labelBounds.x);
    float2 e = abs(r / magnify);
    e.x += 44. - halfW / magnify;
    [branch] if (e.x < 44. && e.y < 15. && e.x + e.y < 55.) {
        bool lower = split && r.y >= 0.;
        float rowWidth = lower ? second : first;
        float2 pos = r;
        pos.x *= max(1., widest / 94.);
        if (split) pos.y = (r.y + (lower ? -8.5 : 8.5)) * (18. / 16.);
        if (abs(pos.x) >= .5 * rowWidth) return panelInk(tint, 0.);
        pos.x += (lower ? 1. : -1.) * .5 * (width - rowWidth);
        pos.x *= min(1., ADAPTIVE_LIMIT / width);
        return panelInk(tint, sqrt(saturate(textCoverage(t.id, pos))));
    }

    q /= magnify;
    float sd = markerDistance(q, direction, onGround, !onGround && t.approximate);
    // Edge distinguishes estimated ground points with a split diamond.
    if (onGround && t.approximate) sd = min(sd, abs(q.x) - 1.6);
    float glyph = saturate(.55 + sd);
    return float4(tint * glyph, glyph);
}

float4 drawEdge(float4 scene,float2 screen,float2 pixels){
    // Keep the minimum HUD margins, without applying its 0.875 floor to
    // the PU2 artwork. This keeps 720p on PU2's original compact glyphs.
    float scale=pixels.y/1080.;
    float safe=max(1.,.875/scale);
    float inset=26.*safe;
    float labelMargin=inset-reach+labelBounds.x+2.;
    float2 size=pixels/scale, px=screen/scale, pivot=.5*size;
    float right=size.x-inset, bottom=size.y*.817-19.*safe;
    float cut=max(size.y*.285,211.*safe);
    float bevel=right-inset-cut;
    if(px.y<inset-reach||px.y>bottom+reach||px.x<inset-reach||px.x>right+reach)return scene;

    ArrowFrame arrows=arrowFrame(pivot,inset,right,bottom,bevel);
    uint side=arrowSide(arrows,px);

    Guide g;
    [branch]if(!loadGuide(g))return scene;
    uint valid=g.valid;
    float2 dx,dz;
    axes(size,dx,dz);
    float2 lo=pivot-inset, hi=float2(right,bottom)-pivot;
    float diag=bevel-pivot.x+pivot.y;
    bool horizontal=side<2;
    float2 items[WF_CAPACITY];
    uint n=0,tail=WF_CAPACITY,selected=WF_CAPACITY;
    float2 anchor=0,caption=0;
    [loop]while(valid){
        uint i=firstbitlow(valid);valid&=valid-1;
        float2 v=targetOffset(g,i);
        if(any(abs(v)>2049.))continue;
        float2 d=dx*v.x+dz*v.y;
        float2 mark=pivot+d;
        // An in-view target owns exactly one marker, including at zero
        // distance. Never normalize its bearing or reserve a perimeter slot.
        [branch]if(all(mark>=inset)&&mark.x<=min(right,bevel+mark.y)&&mark.y<=bottom){
            bool nearby=abs(px.y-mark.y)<=groundRange && abs(px.x-mark.x)<=112.;
            if(!nearby && side==FIELD)continue;
            float2 lab=mark+float2(0,mark.y<inset+44.*safe?groundOffset:-groundOffset);
            lab.x=clamp(lab.x,labelMargin,min(size.x-labelMargin,bevel+lab.y-bevelMargin));
            // Ground and perimeter targets are disjoint. Reuse the free end
            // of the queue for just the obstacles touching this pixel's lane.
            if(side!=FIELD){
                float2 block=groundBlock(arrows,side,min(mark-13.,lab-labelBounds),max(mark+13.,lab+labelBounds));
                if(block.x<block.y)items[--tail]=block;
            }
            if(!nearby)continue;
            float2 q=px-mark,r=px-lab;
            if(dot(abs(q),float2(1,1))>13.&&any(abs(r)>=labelBounds))continue;
            selected=i;anchor=mark;caption=lab;
            break;
        }
        [branch]if(side==FIELD)continue;
        float tx=d.x>=0?d.x/hi.x:-d.x/lo.x;
        float ty=d.y>=0?d.y/hi.y:-d.y/lo.y;
        float t=max(max(tx,ty),(d.x-d.y)/diag);
        float2 hit=pivot+d/t;
        uint lane=hit.y<inset+32.*safe?TOP:hit.y>bottom-32.*safe?BOTTOM:hit.x<pivot.x?LEFT:RIGHT;
        if(lane!=side)continue;
        hit=lerp(pivot,hit,arrowRadius);
        float along=horizontal?hit.x:hit.y;
        float2 carry=float2(along,i);
        [unroll]for(uint j=0;j<WF_CAPACITY-1;++j){
            if(j<n){
                float2 prior=items[j];
                bool swapPair=carry.x<prior.x;
                items[j]=swapPair?carry:prior;
                carry=swapPair?prior:carry;
            }
        }
        items[n]=carry;
        n++;
    }
    bool onGround=selected<WF_CAPACITY;
    [branch]if(!onGround){
        if(n==0)return scene;
        float2 range=arrowRange(arrows,side);
        float low=range.x, high=range.y;
        float gap=min(horizontal?spacing.x:spacing.y,(high-low)/max(1.,float(n)-1.));
        float where=horizontal?px.x:px.y;
        [loop]for(uint j=0;j<n;++j){
            uint remaining=n-1-j;
            float along=clamp(items[j].x,low,high-float(remaining)*gap);
            [loop]for(uint k=WF_CAPACITY;k>tail;--k)
                along=avoidGround(along,items[k-1],low,high,gap,remaining);
            low=along+gap;
            if(abs(where-along)>(horizontal?labelBounds.x:reach))continue;
            selected=uint(items[j].y);
            placeArrow(arrows,side,along,anchor,caption);
            break;
        }
    }
    [branch]if(selected>=WF_CAPACITY)return scene;
    Target target;
    if (!readTarget(g,selected,target)) return scene;
    float2 d = dx * target.offset.x + dz * target.offset.y;
    return paintEdge(scene,px-caption,px-anchor,d,onGround,target,scale);
}
