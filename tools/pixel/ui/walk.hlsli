// Map-only polyline reader. A pixel outside both masks never decodes a
// route. Preserve native player art in the small opening at the centre.
uint walkLineMask(float2 delta,float zoom,float2 limit){
    if(any(abs(delta)>limit+2.))return 0;
    int2 cell=int2(floor(delta/(zoom*float2(28.,22.))+float2(16.,12.)));
    if(any(uint2(cell)>=uint2(32,24)))return 0;
    uint bit=32u*(43u+uint(cell.y))+uint(cell.x);
    if(((p3Raw(9568u+bit/3u)>>(bit%3u))&1u)==0u)return 0;
    return p3NByte(123u,0u)<<8u;
}
float walkInk(float2 px,uint pos,uint bits,float zoom,float2 inkRatio){
    uint2 box=uint2(wordAt(pos+5),wordAt(pos+6));
    float2 lo=float2(box&65535u)-1024.,hi=float2(box>>16)-1024.;
    float radius=clamp(1.25*inkRatio.y,.72,2.4);
#ifdef WALK_LINE_WIDTH
    // Scale the stock stroke after its zoom clamp, independently of captions.
    radius*=WALK_LINE_WIDTH;
#endif
    if(any(px<lo-radius-1.)||any(px>hi+radius+1.))return 0.;
    uint start=(bits>>17)&63u,n=(bits>>11)&63u;
    if(n==0u||start+n>56u)return 0.;
    float2 prev=0.;
    float best=100.;
#ifdef WALK_DASH_PERIOD
    // Measure along the polyline, including bends shorter than one dash.
    float traveled=0.,along=0.;
#endif
    [loop]for(uint i=0;i<n;i++){
        float2 b;
        if(i+1u==n)b=asfloat(uint2(wordAt(pos+1),wordAt(pos+2)));
        else {
            uint p=p3FastWord(2u,67u+start+i);
            b=float2(int(p<<16)>>16,int(p)>>16)*(zoom/16.);
        }
        float2 ab=b-prev,v=px-prev;
        float fraction=saturate(dot(ab,v)/max(dot(ab,ab),.0001));
        float2 q=v-ab*fraction;
#ifdef WALK_DASH_PERIOD
        float segment=length(ab);
        if(dot(q,q)<best)along=traveled+segment*fraction;
        traveled+=segment;
#endif
        best=min(best,dot(q,q));
        prev=b;
    }
    float pixels=max(.1,zoom/max(mapPixelsPerUnit.y,.01));
    float edge=radius-sqrt(best);
#ifdef WALK_DASH_PERIOD
    // Start the first dash at the player opening. Smooth both cut ends.
    float phase=frac((along-7.+.5*WALK_GAP)/WALK_DASH_PERIOD);
    edge=min(edge,(.5-abs(phase-.5))*WALK_DASH_PERIOD-.5*WALK_GAP);
#endif
    return saturate(.5+edge/pixels)*saturate((length(px)-7.)/pixels);
}
float4 walkCaption(float2 r,Target t,float3 tint){
    if(!runInfo(t.id))return 0;
    float2 e=abs(r);
    float hw=.5*labelWidth(t.id)+6.;
    [branch]if(e.x<hw && e.y<15. && e.x+e.y<hw+11.)
        return panelInk(tint,textCoverage(t.id,r));
    return 0.;
}
float4 renderPins(float2 px,float2 inkRatio,float scale,uint viewID,uint mask){
    uint base=259+viewID*82;
    uint pending=((mask>>8)|mask)&255u;
    float4 stroke=0.;
    Target caption=(Target)0;
    float2 saved=0.;
    [loop]while(pending){
        uint idx=firstbitlow(pending);pending&=pending-1;
        uint pos=base+25+7*idx;
        uint bits=wordAt(pos);
        Target t=(Target)0;
        t.id=bits&255;
        if(t.id==0 || t.id>=173 || skipID(t.id))continue;
        t.approximate=(bits&256)!=0;t.arrived=(bits&512)!=0;
        bool pin=(bits&PIN_BIT)!=0;
        float3 tint=accentFor(t,pin&&t.arrived);
#if WALK_LABELS
        [branch]if(!caption.id&&(mask&(1u<<idx))){
            float2 lab=asfloat(uint2(wordAt(pos+3),wordAt(pos+4)));
            if(any(inkRatio>1.)){
                float2 end=asfloat(uint2(wordAt(pos+1),wordAt(pos+2)));
                lab+=clamp(lab-end,-captionGap,captionGap)*max(0.,inkRatio-1.);
            }
            float2 r=(px-lab)/inkRatio;
            if(all(abs(r)<float2(reserveWidth(t.id),reserveHeight(t.id)))){
                caption=t;saved=r;
            }
        }
#endif
        [branch]if((mask&(256u<<idx))&&stroke.a<.999){
            float v=walkInk(px,pos,bits,viewID==2u?.70:1.,inkRatio);
            if(v>stroke.a)stroke=float4(tint*v,v);
        }
    }
#ifdef WALK_LINE_ALPHA
    // Apply once to the winning premultiplied stroke, before caption replacement.
    stroke*=WALK_LINE_ALPHA;
#endif
#if WALK_LABELS
    [branch]if(caption.id){
        float4 plate=walkCaption(saved,caption,accentFor(caption,caption.arrived));
        if(plate.a>0.)stroke=plate;
    }
#endif
    return stroke;
}
