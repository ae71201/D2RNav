// D2RNavM's centre frame, expressed in output pixels. No map UI texture,
// player-icon recognition, visibility toggle, or dependency on its zoom.
#ifdef ADAPTIVE_TEXT
float4 centreLabel(float2 r, uint id, float3 tint, float scale, float halfW) {
#else
float4 centreLabel(float2 r, uint id, float3 tint, float scale) {
    const float halfW=38.;
#endif
    float2 box=abs(r);
    float sd=min(halfW-box.x,12.-box.y);
#if CORNERS == 0
    sd=min(sd,(halfW+9.-box.x-box.y)*.70710678);
#elif CORNERS == 1
    sd=min(sd,4.-length(max(box-float2(halfW-4.,8.),0.)));
#endif
    float fill=saturate(.5+scale*sd);
    if(fill<=0.)return 0;
    float ink=0.,shadow=0.;
    [branch] if(all(box<float2(halfW-3.5,11.5))){
#ifdef ADAPTIVE_TEXT
        r.x*=max(1.,labelWidth(id)/(2.*halfW-12.));
#endif
        ink=textCoverage(id,r)*TEXT_ALPHA;
        shadow=textEffect(id,r)*TEXT_ALPHA;
    }
    // Energy-space blend from the original map captions, extended for
    // adjustable opacity. The OIT target expects premultiplied RGB.
    float paper=PAPER_ALPHA*(1.-ink)*(1.-shadow);
    float weight=paper+ink+(1.-ink)*shadow;
    float3 color=sqrt((PAPER*PAPER*paper+tint*tint*ink)*weight);
    return float4(color,weight)*fill;
}

#if defined(ADAPTIVE_TEXT) && TEXT_ON
#include "adaptive_edge.hlsli"
#endif

void centralEdge(float2 local,float2 size,out float4 result) {
    result=0;
    float scale=clamp(size.y/1080.,.8,2.5);
    float2 frame=size/scale;
    float2 limit=min(float2(.24,.255)*frame-16.,float2(428.,253.))*EDGE_RANGE;
    float2 home=float2(2,-8);
    // The profile already guarantees this for all supported views. Retain
    // the guard if a different viewport is used at runtime.
    float2 player=float2(min(164.,.114*frame.x),.076*frame.y)+2.;
    float2 margin=max(0.,min(limit-player,frame*.5-limit-38.));
    float2 shift=clamp(home+frame*EDGE_OFFSET,-margin,margin);
    float2 translation=shift-home;
    float2 px=(local-size*.5)/scale-shift;
    [branch] if(any(abs(px)>limit+14.))return;
    Guide g;
    if(!loadGuide(g) || (HIDE_TOWN && town(g.area)))return;
    float2 dx,dz;
    axes(frame,dx,dz);
    // Positions are projected from world coordinates, never map coordinates.
    // In-view diamonds stay at their actual screen coordinates.
    float2 marks[WF_CAPACITY], labs[WF_CAPACITY];
    uint ids[WF_CAPACITY];
    uint pending=g.valid,n=0;
    [unroll] for(uint z=0;z<WF_CAPACITY;++z){ marks[z]=0;labs[z]=0;ids[z]=0; }
    bool needCaption=false;
    float4 markerInk=0;
    [loop] while(pending){
        uint slot=firstbitlow(pending);
        pending&=pending-1;
        Target t;
        if(!readTarget(g,slot,t) || any(abs(t.offset)>2049.) || (HIDE_ARRIVED&&t.arrived))continue;
#if HIDE_TARGETS
        if(targetHidden(t.id))continue;
#endif
        float2 d=dx*t.offset.x+dz*t.offset.y-home;
        float2 dir=d*rsqrt(max(.000001,dot(d,d)));
        // Clip the original player-to-target ray against the translated
        // rectangle. Moving the frame must not steer arrows or move pins.
        float2 side=limit+sign(d)*translation;
        float ratio=max(abs(d.x)/side.x,abs(d.y)/side.y);
        float2 m=d/max(1.,ratio)-translation;
        if(ratio>1. && n>0){
            // Project earlier marks onto this ray. A radius of 21 can
            // exclude at most two neighbouring steps 22 pixels apart.
            uint blocked=0;
            [loop] for(uint k=0;k<n;++k){
                float2 e=m-marks[k];
                int j=clamp(int(floor(dot(e,dir)/22.)),0,7);
                e-=j*22.*dir;
                if(dot(e,e)<441.)blocked|=1u<<j;
                e-=22.*dir;
                if(dot(e,e)<441.)blocked|=2u<<j;
            }
            float retreat=22.*min(n,uint(firstbitlow(~blocked)));
            m-=dir*min(retreat,max(0.,length(m+translation)-24.));
        }
        marks[n]=m;
#if MARKER_ON
        float2 q=px-m;
        [branch] if(all(abs(q)<20.)){
            float amount=0.;
#if ARROW == 0
            if(ratio>1.) {
                float x=dot(q,dir)/ARROW_SIZE;
                float s=abs(dot(q,float2(-dir.y,dir.x)))/ARROW_SIZE;
                float a=min((.51*(11.-x)-s)*.891,(x+3.+s*.8)*.781);
                if(HOLLOW && t.approximate)a=min(a,max(s-.51*(6.-x),-x-.75-s*.86));
                amount=saturate(.5+scale*ARROW_SIZE*a);
            } else
#endif
#if GROUND == 0
            if(ratio<=1.){
                float diamond=(STROKE*.5-abs(abs(q.x)+abs(q.y)-7.*MARK_SIZE))*.70710678;
                if(HOLLOW && t.approximate)diamond=min(diamond,abs(q.x)-1.25);
                amount=saturate(.5+scale*diamond);
            } else
#endif
            amount=marker(q,dir,ratio<=1.,t.approximate);
            amount*=MARK_ALPHA;
            if(amount>markerInk.a)markerInk=float4(tintFor(t.id,t.arrived)*amount,amount);
        }
#endif
#if TEXT_ON
#ifndef ADAPTIVE_TEXT
        float2 bearing=m+translation;
        float2 lab=m-bearing/max(max(abs(bearing.x)/54.,abs(bearing.y)/26.),.001);
        lab=clamp(lab,38.-limit,limit-38.);
        needCaption=needCaption||abs(lab.x-px.x)<39.;
        labs[n]=lab;
#endif
        ids[n]=t.id|(uint(t.arrived)<<8);
#ifdef ADAPTIVE_TEXT
        ids[n]|=uint(ratio<=1.)<<9;
#endif
#endif
        ++n;
    }
    if(markerInk.a>0.){result=markerInk;return;}
#if defined(ADAPTIVE_TEXT) && TEXT_ON
    result=edgeCaptions(px,limit,translation,shift,scale,n,marks,ids);
#elif TEXT_ON
    // Below M's smallest standard frame (640x480), one column may
    // run out of space. Permit a bounded fallback into adjacent columns.
    bool compact=any(EDGE_RANGE<1.) && any(limit<float2(176.,137.));
    [branch] if(!needCaption&&!compact)return;
    [loop] for(uint i=0;i<n;++i){
        float2 lab=labs[i];
        float y=lab.y;
        [loop] for(uint j=1;j<=(compact?37:10);++j){
            bool conflict=all(abs(lab+(compact?shift:translation))<float2(51,19));
            [loop] for(uint k=0;k<n;++k){
                conflict=conflict || all(abs(lab-marks[k])<float2(49,compact?24:18));
                if(k<i)conflict=conflict||all(abs(lab-labs[k])<float2(82,25));
            }
            if(!conflict)break;
            uint row=j;
            if(j>10){
                // Prefer the side closest to the original label, then
                // the middle, then the other side. Keep a two-pixel inset.
                uint cell=j-11;
                lab.x=(1.-float(cell/9))*(limit.x-40.)*(labs[i].x<0.?-1.:1.);
                row=cell%9;
                y=0.;
            }
            lab.y=clamp(y+(row%2?1.:-1.)*float((row+1)/2)*26.,14.-limit.y,limit.y-14.);
        }
        labs[i]=lab;
        [branch] if(all(abs(px-lab)<float2(39,13))){
            uint id=ids[i]&255;
            result=centreLabel(px-lab,id,tintFor(id,ids[i]>255),scale);
            break;
        }
    }
#endif
}
