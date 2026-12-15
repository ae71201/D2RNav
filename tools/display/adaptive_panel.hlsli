// Local panel coordinates are design pixels before PANEL_SCALE. Only the
// text may contract. Keep a six-pixel rim on both sides, plus marker space.
static const float cellRim=12.+28.*MARKER_ON;
static const float colGap=PITCH.x-116.;

float panelRadius() {
    float room=(1920.*min(ANCHOR.x,1.-ANCHOR.x)-24.)/PANEL_SCALE;
    float widest=COLS*(ADAPTIVE_MAX_WIDTH+cellRim)+(COLS-1)*colGap;
    return min(room,.5*widest);
}

float4 adaptiveRow(Guide g, float2 p, uint start, uint cols) {
    if(abs(p.y)>=15.)return 0;

    // Walk only this row, in the order of the unhidden mask bits. Save
    // physical slots so repeated names still resolve to distinct arrows.
    uint bits=g.valid;
    [loop] for(uint i=0;i<start;++i)bits&=bits-1;
    uint4 slots=0;
    float4 natural=0;
    [unroll] for(uint j=0;j<COLS;++j){
        if(j<cols){
            uint slot=firstbitlow(bits);
            slots[j]=slot;
            natural[j]=labelWidth(min(172u,guideLabel(slot)));
            bits&=bits-1;
        }
    }

    // The anchor limits always leave at least 116 design pixels per cell.
    // Preserve short names first, then distribute excess in proportion to
    // the remaining text. Empty vector lanes contribute no text width.
    float overhead=cols*cellRim+(cols-1)*colGap;
    float4 keep=min(natural,48.);
    float4 extra=natural-keep;
    float room=2.*panelRadius()-overhead-dot(keep,1.);
    float4 fitted=keep+extra*saturate(room/max(1.,dot(extra,1.)));
    float span=overhead+dot(fitted,1.);
    if(abs(p.x)>=span*.5)return 0;

    // Inclusive prefix sums of cell widths plus inter-cell gutters.
    float4 ends=fitted+cellRim+colGap;
    ends.yzw+=ends.xyz;
    ends.zw+=ends.xy;
    float x=p.x+span*.5;
    uint col=uint(x>=ends.x)+uint(x>=ends.y)+uint(x>=ends.z);
    float halfWidth=.5*(fitted[col]+cellRim);
    float2 q=float2(x-ends[col]+colGap+halfWidth,p.y);
    if(!onPaper(q,float2(halfWidth,15.)))return 0;

    Target t;
    if(!readTarget(g,slots[col],t))return 0;
    float3 tint=tintFor(t.id,t.arrived);
#if MARKER_ON
    if(q.x+halfWidth<28.){
        bool ground=!t.approximate && dot(t.offset,t.offset)<=36.;
        float a=marker(q+float2(halfWidth-15.,0),isometric(t.offset),ground,t.approximate);
        return overPaper(tint,a*MARK_ALPHA,0.);
    }
    q.x-=14.;
#endif
    q.x*=natural[col]/max(1.,fitted[col]);
    return caption(t.id,q,tint);
}
