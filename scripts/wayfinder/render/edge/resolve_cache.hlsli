#include "cache.hlsli"

// One layout dispatch, no retained frame dependency. With no room or a
// different projection in Resolve, use the unmodified MU4 drawing path.
float4 muEdge(float4 scene,float2 screen,float2 pixels){
    uint nc,nb,stride;
    counts.GetDimensions(nc,stride);bins.GetDimensions(nb,stride);
    if(min(nc,nb)<4)return scene;
    uint2 tile=min(uint2(screen/pixels*MU_GRID),MU_GRID-1);
    uint sx=(tile.x&3)*8,sy=(tile.y&3)*8;
    uint ix=MU_START+(tile.x>>2),iy=MU_ROW+(tile.y>>2);
    // The first bin is usually available. Use constant indices there.
    uint b=1;
    uint mask=0;
    bool cached=false;
    uint key=muKey(),view=muView(pixels);
    [branch] if(muUsed(counts[1])<=MU_START) {
        mask=(bins[1].words[ix]>>sx)&(bins[1].words[iy]>>sy)&255;
        cached=bins[1].words[MU_END]==MU_MAGIC && bins[1].words[MU_VIEW]==view && bins[1].words[MU_KEY]==key;
    } else {
        b=muUsed(counts[2])<=MU_START?2:3;
        mask=(bins[b].words[ix]>>sx)&(bins[b].words[iy]>>sy)&255;
        cached=muUsed(counts[b])<=MU_START && bins[b].words[MU_END]==MU_MAGIC && bins[b].words[MU_VIEW]==view && bins[b].words[MU_KEY]==key;
    }
    [branch] if(cached && !mask)return scene;
    if(muUsed(counts[0])>WF_LIMIT||bins[0].words[WF_STATUS]!=(WF_VERSION|WF_GUIDING))return scene;
    [branch] if(!cached)return drawEdge(scene,screen,pixels);
    float scale=pixels.y/1080.;
    float safe=max(1.,.875/scale),inset=26.*safe;
    float2 size=pixels/scale, px=screen/scale;
    float right=size.x-inset, bottom=size.y*.817-19.*safe;
    float bevel=right-inset-max(size.y*.285,211.*safe);
    if(px.y<inset-reach||px.y>bottom+reach||px.x<inset-reach||px.x>right+reach)return scene;
    uint side=FIELD;
    if(px.y<=inset+strip.y)side=TOP;
    else if(px.y>=bottom-strip.y)side=BOTTOM;
    else if(px.x<=inset+strip.x)side=LEFT;
    else if(px.x>=min(right,bevel+px.y)-(strip.x+labelBounds.y+1.))side=RIGHT;
    [loop]while(mask) {
        uint idx=firstbitlow(mask);mask&=mask-1;
        uint at=MU_RECORD+idx*7;
        uint bits=bins[b].words[at];
        uint lane=bits>>10;
        // Keep MU4 pixel rounding on exact glyph and chamfer boundaries.
        precise float2 q=px-asfloat(uint2(bins[b].words[at+1],bins[b].words[at+2]));
        precise float2 r=px-asfloat(uint2(bins[b].words[at+3],bins[b].words[at+4]));
        if(lane==FIELD) {
            if(abs(q.y)>groundRange||abs(q.x)>112.)continue;
            if(dot(abs(q),float2(1,1))>13.&&any(abs(r)>=labelBounds))continue;
        } else {
            if(lane!=side||(side<2?abs(q.x)>labelBounds.x:abs(q.y)>reach))continue;
        }
        Target t=(Target)0;
        t.id=bits&255;
        if(t.id==0||t.id>=173)return scene;
        t.approximate=(bits&256)!=0;t.arrived=(bits&512)!=0;
        float2 d=asfloat(uint2(bins[b].words[at+5],bins[b].words[at+6]));
        return paintEdge(scene,r,q,d,lane==FIELD,t,scale);
    }
    return scene;
}
