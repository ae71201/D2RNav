#include "packet.hlsli"
Texture2D<float4> opaque:register(t10);
Texture2D<float4> accum:register(t11);
Texture2D<float4> trans:register(t12);
Texture2D<float4> additive:register(t13);
struct F {float4 p:SV_Position;float2 tex:TEXCOORD0;float2 screen:TEXCOORD1;};
float4 loadAt(Texture2D<float4> tex,float2 uv){
 uint w,h;tex.GetDimensions(w,h);
 return tex.Load(int3(int2(uv*float2(w,h)),0));
}
float sampleBit(uint i,float2 scale,float2 bias){
 // Estimate each T11 cell from samples inside its own footprint. Single-pixel
 // particle streaks and pixels lost to depth must not flip a whole packet.
 uint w,h;accum.GetDimensions(w,h);
 float2 size=float2(w,h),mid=(signalUV(i,w*abs(scale.x)<499.5)*scale+bias)*size;
 int2 c=int2(floor(mid));
 float2 step=abs(scale)*size*float2(4.2/1920.,4.5/1080.);
 float4 a=accum.Load(int3(c,0));
 float signal=a.r-a.b;
 [branch]if(min(step.x,step.y)>=2.65){
   int2 lo=int2(floor(mid-.31*step)),hi=int2(floor(mid+.31*step));
   float4 b=accum.Load(int3(lo,0)),d=accum.Load(int3(hi,0));
   float x0=signal,x1=b.r-b.b,x2=d.r-d.b;
   float vote=max(min(x0,x1),min(max(x0,x1),x2));
   // At low resolutions two probes may hit the same column. A missing
   // carrier has no green reference, so use a valid copy from the other side.
   signal=a.g<.012 && max(b.g,d.g)>.025?(b.g>d.g?x1:x2):vote;
 }
 return signal;
}
bool synced(float2 scale,float2 bias){
 [unroll]for(uint j=0;j<4;j++){
  float v=sampleBit(j,scale,bias);
  if((j==0||j==3?v:-v)<.02)return false;
 }
 return true;
}
#define TILE_HINT
#include "labels.hlsli"
#include "layout.hlsli"

#include "decode.hlsli"
bool hint(uint idx,float2 scale,float2 bias){
 uint meta;uint4 a,b;
 if(!readPacket(scale,bias,meta,a,b))return true;
 float2 centre=(float2(idx%8,idx/8)+.5)*float2(112,92)-float2(448,276);
 return layoutInk(centre,float2(428,253),3.2,1,meta,a,b).w>0;
}
// The two wings are independent. Keep unoccupied parts of the image native.
bool wing(uint offset,float2 scale,float2 bias){
 bool high=offset==30;
 bool used=sampleBit(offset,scale,bias)>0||sampleBit(offset+1,scale,bias)>0;
 if(!high)used=used||sampleBit(29,scale,bias)>0;
 return used;
}
float4 main(F f):SV_Target{
 float2 inv=float2(ddx(f.screen.x),ddy(f.screen.y));
 float2 step=float2(ddx(f.tex.x),ddy(f.tex.y));
 float2 pos=f.screen*float2(1920,1080);
 float start=abs(inv.x)>1./499.5?780.:834.;
 bool src=pos.x>=start-3&&pos.x<1923-start&&pos.y<20;
 bool wire=(pos.y<2||f.screen.y<abs(inv.y))&&pos.x>=96&&pos.x<1824;
 // Make the quad derivatives part of the guard. FXC otherwise sinks ddy(tex.y)
 // inside a divergent first-row branch where the second row may be inactive.
 [branch]if(all(abs(float4(step,inv))>0)&&(src||wire)&&pos.y<22){
   float2 scale=step/inv;
   float2 bias=f.tex-f.screen*scale;
   float4 v=loadAt(accum,f.tex);
   bool tag=max(v.r,v.b)>.6&&v.g>.32&&min(v.r,v.b)<.2*max(v.r,v.b);
   bool inside=pos.x>=start&&pos.x<1920-start&&pos.y<18;
   bool ok=false;
   [branch]if(wire||(!tag&&inside))ok=synced(scale,bias);
   [branch]if(ok&&wire&&(pos.x<528||pos.x>=1536))
      wire=wing(pos.x<528?27:30,scale,bias);
   [branch]if(ok&&inside&&pos.y>=9)
      inside=wing(27,scale,bias)||wing(30,scale,bias);
   bool remove=src&&((ok&&inside)||tag);
   [branch]if(remove||(ok&&wire)){
     float3 base=loadAt(opaque,f.tex).rgb;
     if(!remove&&v.w>0){
       float4 w=loadAt(trans,f.tex);
       base=lerp(v.rgb/v.w*w.rgb,base,saturate(w.w));
     }
     base+=loadAt(additive,f.tex).rgb;
     [branch]if(ok&&wire){
       uint i=lineBit(uint((pos.x-96.)/6.));
       bool one;
       [branch]if(i<240)one=sampleBit(i,scale,bias)>0;
       else one=hint(i-240,scale,bias);
       return float4(one?.55:.006,base.g,one?.006:.55,0);
     }
     return float4(base,0);
   }
 }
 return 12345.625;
}

