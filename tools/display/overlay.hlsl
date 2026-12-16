// This program only replaces the native transparent Resolve permutation.
// No additional textures, constants or light-bin writes are required.
#define NAV_PANEL 1
#define NAV_EDGE 2
#include "receiver.hlsli"
#include "display.hlsli"
Texture2D<float4> opaque : register(t10);
Texture2D<float4> accum : register(t11);
Texture2D<float4> trans : register(t12);
Texture2D<float4> additive : register(t13);
SamplerState nearest : register(s0);
cbuffer Frame : register(b3) { float4 camera[24]; }

#include "target.hlsli"
#include "projection.hlsli"
#include "settings.hlsli"
#include "atlas.hlsli"

bool town(uint id) { return id==1 || id==40 || id==75 || id==103 || id==109; }

float3 tintFor(uint id, bool arrived) {
    if (arrived) return ARRIVED;
    uint color = customColor(id);
    if (color != 0) return float3((color>>16)&255,(color>>8)&255,color&255)/255.;
    if (id == WAYPOINT_ID) return WAYPOINT;
    if (boss(id)) return BOSS;
    return mission(id) ? QUEST : NORMAL;
}

// The native OIT sum stores premultiplied colour and accumulated weight.
float4 overPaper(float3 color, float alpha, float shadow) {
    float clear = (1-alpha)*(1-shadow);
    return float4(color*alpha + PAPER*(clear*PAPER_ALPHA), 1-clear*(1-PAPER_ALPHA));
}

bool onPaper(float2 p, float2 extent) {
    float2 d = abs(p)-extent;
#if CORNERS == 1
    return length(max(d+5.,0.)) < 5.;
#elif CORNERS == 2
    return all(d<0.);
#else
    return all(d<0.) && d.x+d.y < -4.;
#endif
}

float4 caption(uint id, float2 p, float3 tint) {
#if TEXT_ON
    float ink=textCoverage(id,p);
    return overPaper(tint,ink*TEXT_ALPHA,textEffect(id,p)*TEXT_ALPHA);
#else
    return overPaper(tint,0.,0.);
#endif
}

// All marker distances use design pixels before panel or Edge scaling.
// A ground marker must stay inside the fixed |x|+|y|<=13 cache clip.
float marker(float2 q, float2 bearing, bool ground, bool approx) {
#if MARKER_ON
    if (ground) {
        float2 e=abs(q);
#if GROUND == 1
        float distance=abs(length(e)-4.6*MARK_SIZE);
#elif GROUND == 2
        float distance=max(min(e.x,e.y),max(e.x,e.y)-5.7*MARK_SIZE);
#else
        float distance=abs(e.x+e.y-7.*MARK_SIZE);
#endif
        float sd=STROKE*.5-distance;
#if HOLLOW
        if (approx) sd=min(sd,e.x-1.6);
#endif
        return saturate(.55+sd);
    }
    float len2=dot(bearing,bearing);
    float2 dir=len2<.0001 ? float2(0,-1) : bearing*rsqrt(len2);
    float x=dot(q,dir)/ARROW_SIZE, y=abs(dot(q,float2(-dir.y, dir.x)))/ARROW_SIZE;
#if ARROW == 0 && defined(ADAPTIVE_TEXT)
    float sd=min(.51*(10.5-x)-y,x+2.1+y*.86);
#if HOLLOW
    if(approx)sd=min(sd,max(y-.51*(6.-x),-x-.75-y*.86));
#endif
    return saturate(.55+sd*ARROW_SIZE);
#else
    float outer=(8.6-x)*.465-y;
#if ARROW == 1
    float inside=x+4.9;
#elif ARROW == 2
    float inside=min(x+4.9,STROKE*.9-outer);
#else
    float inside=x+1.35+y*.56;
#endif
    float sd=min(outer,inside);
#if HOLLOW
    if (approx) {
        // A broken shaft still reads as an estimate for the open chevron.
#if ARROW == 2
        sd=min(sd,abs(x-1.)-1.1);
#else
        sd=min(min(outer,inside),max(STROKE*.52-outer, STROKE*.6-inside));
#endif
    }
#endif
    return saturate(.55+sd*ARROW_SIZE);
#endif
#else
    return 0;
#endif
}

#if NAV_STYLE == NAV_PANEL
#if defined(ADAPTIVE_TEXT) && TEXT_ON
#include "adaptive_panel.hlsli"
#else
uint slotAt(uint valid, uint index) {
    [loop] for(uint i=0; i<index && i<WF_CAPACITY; ++i) valid&=valid-1;
    return firstbitlow(valid);
}
#endif

float4 drawPanel(float2 p) {
    Guide g;
    if(!loadGuide(g)) return 0;
#if HIDE_TOWN
    if(town(g.area)) return 0;
#endif
#if HIDE_ARRIVED || HIDE_TARGETS
    uint todo=g.valid;
    [loop] while(todo) {
        uint i=firstbitlow(todo);todo&=todo-1;
#if HIDE_TARGETS
        if(targetHidden(guideLabel(i)))g.valid&=~(1u<<i);
#endif
#if HIDE_ARRIVED
        if(isArrived(targetOffset(g,i),((g.approx>>i)&1)!=0))g.valid&=~(1u<<i);
#endif
    }
    if(!g.valid)return 0;
#endif
    uint n=countbits(g.valid), rows=(n+COLS-1)/COLS;
    float top=rows<=1 ? 0 : -(float(rows)-1.5)*PITCH.y;
    int row=int(floor((p.y-top)/PITCH.y+.5));
    if(uint(row)>=rows) return 0;
    uint start=uint(row)*COLS, cols=min(n-start,COLS);
#if defined(ADAPTIVE_TEXT) && TEXT_ON
    return adaptiveRow(g,float2(p.x,p.y-(top+PITCH.y*row)),start,cols);
#else
    int col=int(floor(p.x/PITCH.x+float(cols)*.5));
    if(uint(col)>=cols) return 0;
    float2 q=p-float2((col+.5-cols*.5)*PITCH.x,top+PITCH.y*row);
    if(!onPaper(q,float2(58,15))) return 0;
    Target t;
    if(!readTarget(g,slotAt(g.valid,start+uint(col)),t)) return 0;
    float3 tint=tintFor(t.id,t.arrived);
#if MARKER_ON
#if TEXT_ON
    if(q.x < -30.)
#endif
    {
        bool ground=!t.approximate && dot(t.offset,t.offset)<=36.;
        float a=marker(q+float2(TEXT_ON?43:0,0),isometric(t.offset),ground,t.approximate);
        return overPaper(tint,a*MARK_ALPHA,0.);
    }
#endif
    return caption(t.id,q-float2(MARKER_ON?14:0,0),tint);
#endif
}
#else
#if defined(ADAPTIVE_TEXT)
#include "styled_edge.hlsli"
#else
#include "central.hlsli"
#endif
#endif

float4 main(float4 pixel : SV_Position, float2 uv : TEXCOORD0) : SV_Target {
    float4 sum=accum.Sample(nearest,uv);
    float4 reveal=trans.Sample(nearest,uv);
    float3 base=opaque.Sample(nearest,uv).rgb;
    float3 extra=additive.Sample(nearest,uv).rgb;
    float2 inv=camera[1].zw, local=pixel.xy-camera[2].xy;
    bool hasView=all(inv>0)&&all(inv<.01);
    float4 layer=0;
#if NAV_STYLE == NAV_PANEL
    float2 p=((hasView ? local*inv : uv)-ANCHOR)*float2(1920,1080)/PANEL_SCALE;
#if defined(ADAPTIVE_TEXT) && TEXT_ON
    [branch] if(all(abs(p)<=float2(panelRadius()+1.,PANEL_BOUNDS.y)))layer=drawPanel(p);
#else
    [branch] if(all(abs(p)<=PANEL_BOUNDS))layer=drawPanel(p);
#endif
#else
    [branch] if(hasView){
        float2 pixels=round(1./inv);
        bool draw=all(pixels>=float2(640,360))&&all(local>=0)&&all(local<pixels);
        [branch] if(draw)centralEdge(local,pixels,layer);
    }
#endif
    [branch] if(layer.a>0) {
        sum=f16tof32(f32tof16(sum+layer*7.));
        reveal.a=round(saturate(reveal.a*(1-layer.a))*255.)/255.;
    }
    float3 lit=sum.a>0 ? lerp(sum.rgb/sum.a*reveal.rgb,base,saturate(reveal.a)) : base;
    return float4(lit+extra,0);
}
