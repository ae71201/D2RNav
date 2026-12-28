// Positive distance inside the marker. Preserve each preset's silhouette.
float markerDistance(float2 q, float2 direction, bool diamond, bool approximate) {
    float ring = abs(abs(q.x) + abs(q.y));
    float2 dir = direction * rsqrt(max(dot(direction, direction), .0001));
    float x = dot(q, dir), y = abs(dot(q, float2(-dir.y, dir.x)));
    float sdf = diamond ? abs(ring - 7) - 1.65 :
                max(y - .51 * (10.5 - x), -x - 2.1 - y * .86);
    if (approximate) sdf = max(sdf, min(.51 * (6 - x) - y, x + .75 + y * .86));
    return -sdf;
}

static const float magnify=1.2,reach=22.8;

float4 paintEdge(float4 scene, float2 r, float2 q, float2 direction,
                 bool onGround, Target t, float scale) {
    uint run = runInfo(t.id);
    if (!run) return 0;
    float3 tint = accentFor(t, onGround && t.arrived);
    float2 e=abs(r);
    float hw=.5*labelWidth(t.id)+6.;
    [branch] if(e.x<hw && e.y<15. && e.x+e.y<hw+11.)
        return panelInk(tint,textCoverage(t.id,r));
    if(any(abs(q)>reach))return 0.; // Rounded cache box beyond the cut corner.
    q /= magnify*1.00000;
    float sd = markerDistance(q, direction, onGround, !onGround && t.approximate);
    // Edge distinguishes estimated ground points with a split diamond.
    if (onGround && t.approximate) sd = min(sd, abs(q.x) - 1.6);
    // Same 50% contour and bearing. Bound the antialias transition
    // in scene pixels, with a milder slope for diagonal diamond edges.
    float slope = clamp((onGround ? .96 : 1.20) * scale, 1., 2.2);
    float a = saturate(.5 + (sd + .05) * slope);
    float glyph = lerp(a, a*a*(3.-2.*a), .30);
    return float4(tint * glyph, glyph);
}

#if MAP_MODE
float4 renderPins(float2 px,float2 inkRatio,float scale,uint viewID,uint mask){
    const float2 origin=0.;
#else
float4 renderPins(float2 px,float2 origin,float2 limit,float2 units,float scale,uint viewID,float2 size){
#endif
    float4 layer=0,scene=0;
    uint base=259+viewID*82;
    #if !MAP_MODE
    float2 bounds=viewID?limit+23.:size*.5;

    uint2 cell=min(uint2(saturate(.5+.5*(px-origin)/bounds)*uint2(64,36)),uint2(63,35));
    uint mask=p3NByte(base-216u+cell.x/4u,cell.x&3u)&p3NByte(base-200u+cell.y/4u,cell.y&3u);
    #endif

    Target label=(Target)0;float2 saved=0.;bool nearTarget=false;
    [loop]while(mask) {
        uint idx=firstbitlow(mask);mask&=mask-1;
        uint bits;
        float2 mark,lab,d;

        uint pos=base+25+7*idx;
        uint4 coords=0;
        [loop]for(uint n=1u;n<=4u;++n)coords=uint4(coords.yzw,wordAt(pos+n));
        mark=origin+asfloat(coords.xy);
        lab=origin+asfloat(coords.zw);
        #if MAP_MODE
        precise float2 q=(px-mark)/inkRatio;
        lab+=clamp(lab-mark,-captionGap,captionGap)*max(0.,inkRatio-1.);
        precise float2 r=(px-lab)/inkRatio;
        if(any(abs(q)>reach)&&any(abs(r)>captionSpan))continue;
        #else
        if(any(abs(px-mark)>reach)&&any(abs(px-lab)>float2(.5*ADAPTIVE_MAX_WIDTH+7.,15.)))continue;
        #endif
        bits=wordAt(pos);
        Target t=(Target)0;
        t.id=bits&255;
        if(t.id==0 || t.id>=173 || skipID(t.id))continue;
        t.approximate=(bits&256)!=0;t.arrived=(bits&512)!=0;
        if(false)continue;bool pin=(bits&PIN_BIT)!=0;
        // Give the 2.1.0 marker priority at a close caption boundary.
        #if !MAP_MODE
        precise float2 q=ART_LOCAL(px-mark);
        precise float2 r=ART_LOCAL(px-lab);
        #endif
        [branch]if(all(abs(q)<=reach)){
            uint2 dir=0;
            [loop]for(uint h=5u;h<=6u;++h)dir=uint2(dir.y,wordAt(pos+h));
            d=asfloat(dir);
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
 return layer;
}
