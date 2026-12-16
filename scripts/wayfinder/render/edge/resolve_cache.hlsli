#include "cache.hlsli"
#include "placement.hlsli"

// Same 2.1.0 mask and seven-word records. In the normal case the pixel
// shader just intersects two masks and draws the affected cached shapes.
void cachedDraw(float4 scene,float2 screen,float2 pixels,inout float4 layer) {
    float scale=pixels.y/1080.;
    float2 size=pixels/scale;
    float2 px=screen/scale;
    float2 origin=.5*size+float2(2.,-8.);
    float2 limit=min(float2(.24,.255)*size-16.,float2(428.,253.));
#ifdef NAV_BUILDER
    limit*=EDGE_RANGE;
    origin+=size*EDGE_OFFSET;
#endif
    [branch]if(any(abs(px-origin)>limit+reach))return;
    uint nc,nb,stride;
    counts.GetDimensions(nc,stride);bins.GetDimensions(nb,stride);
    if(min(nc,nb)<4)return;
    uint b=muBin();
    uint mask=0;
    bool cached=false;
#ifndef NAV_CUSTOM_WIDTHS
    [branch]if(b!=0){
        uint2 tile=min(uint2(screen/pixels*MU_GRID),MU_GRID-1);
        mask=(bins[b].words[MU_START+(tile.x>>2)]>>((tile.x&3)*8))
             &(bins[b].words[MU_ROW+(tile.y>>2)]>>((tile.y&3)*8))&255;
        cached=bins[b].words[MU_END]==MU_MAGIC && bins[b].words[MU_VIEW]==muView(pixels)
             && bins[b].words[MU_KEY]==muKey();
    }
#endif
    uint4 fallbackScratch[16];
    [branch]if(cached){
        [branch]if(!mask)return;
        if(muUsed(counts[0])>WF_LIMIT||bins[0].words[WF_STATUS]!=(WF_VERSION|WF_GUIDING))return;
    }else{
        // No layout was available for this viewport. Do not consume an
        // old frame or switch back to the old perimeter projection.
        Guide g=(Guide)0;
        [branch]if(!loadGuide(g))return;
#if defined(NAV_BUILDER) && HIDE_TOWN
        if(g.area==1||g.area==40||g.area==75||g.area==103||g.area==109)return;
#endif
        uint n=placeTargets(g,size,fallbackScratch);
        mask=(1u<<n)-1;
    }

    Target label=(Target)0;float2 saved=0.;bool nearTarget=false;
    [loop]while(mask) {
        uint idx=firstbitlow(mask);mask&=mask-1;
        uint bits;
        float2 mark,lab,d;
        [branch]if(cached) {
            uint at=MU_RECORD+idx*7;
            mark=asfloat(uint2(bins[b].words[at+1],bins[b].words[at+2]));
            lab=asfloat(uint2(bins[b].words[at+3],bins[b].words[at+4]));
            if(any(abs(px-mark)>reach) && any(abs(px-lab)>float2(.5*ADAPTIVE_MAX_WIDTH+7.,15.)))continue;
            bits=bins[b].words[at];
            d=asfloat(uint2(bins[b].words[at+5],bins[b].words[at+6]));
        }else{
            mark=origin+asfloat(fallbackScratch[idx].xy);
            lab=origin+asfloat(fallbackScratch[8+idx].xy);
            bits=fallbackScratch[8+idx].w;
            d=asfloat(fallbackScratch[idx].zw);
        }
        Target t=(Target)0;
        t.id=bits&255;
        if(t.id==0 || t.id>=173)continue;
        t.approximate=(bits&256)!=0;t.arrived=(bits&512)!=0;
        bool pin=(bits&PIN_BIT)!=0;
        // Give the 2.1.0 marker priority at a close caption boundary.
        precise float2 q=px-mark;
        precise float2 r=px-lab;
        [branch]if(all(abs(q)<=reach)){
            float4 ink=paintEdge(scene,1000.,q,d,pin,t,scale);
            if(ink.a>0.){layer=ink;mask=0u;}
        }
        if(label.id==0 && all(abs(r)<float2(.5*ADAPTIVE_MAX_WIDTH+7.,15.))){
            float2 room=float2(reserveWidth(t.id),reserveHeight(t.id))-abs(r);
            if(all(room>0.) && room.x+room.y>4.){
                label=t;saved=r;nearTarget=pin;
            }
        }
    }
    [branch]if(layer.a==0. && label.id!=0)
        layer=paintEdge(scene,saved,1000.,0.,nearTarget,label,scale);
}
float4 muEdge(float4 scene,float2 screen,float2 pixels) {
    float4 layer=scene;
    cachedDraw(scene,screen,pixels,layer);
    return layer;
}
