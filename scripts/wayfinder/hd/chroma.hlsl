#ifdef AUX
Texture2D<float4> Scene:register(t12);
cbuffer FrameBounds:register(b4){float4 view;}
float mapX(float x){return lerp(view.y,view.z,x);}
#else
Texture2D<float4> Scene:register(t10);
float mapX(float x){return x;}
#endif
#include "channel.hlsli"
struct Fragment {float4 pos:SV_Position;float4 packed:TEXCOORD0;};
float4 main(Fragment f):SV_Target{
 float2 uv=f.packed.zw;
 float4 estimate=0;
 [branch]if(uv.y<.0076 && abs(uv.x-.5)<.454){
  uint w,h;Scene.GetDimensions(w,h);
  float2 size=float2(w,h);
  [branch]if(header(size)){
   // Keep the original green. Sample chroma beyond the footprint of
   // a 2x bilinear upscale too, even when the scene is now full-size.
   float x=mapX(uv.x)*w-.5;
   // Probe the last repaired texel, before any uncovered bilinear tail.
   int probe=max(1,int(ceil(3.6*h/1080.-.5))-1);
   float2 l=Scene.Load(int3(int(mapX(lineCentre(0))*w),probe,0)).rb;
   float2 m=Scene.Load(int3(int(mapX(lineCentre(1))*w),probe,0)).rb;
   float reach=min(l.r-l.g,m.g-m.r)>.023?8.:3.6;
   int r=max(2,int(ceil(reach*h/1080.)));
   float3 a=Scene.Load(int3(int(floor(x)),r,0)).rgb;
   float3 b=Scene.Load(int3(int(floor(x))+1,r,0)).rgb;
   float3 c=lerp(a,b,frac(x));
   float u=uv.x*1920.;
   bool occupied=u>=521&&u<1543;
   [branch]if(!occupied){
     if(u<521)occupied=bitAt(size,27)||bitAt(size,28)||bitAt(size,29);
     else occupied=bitAt(size,30)||bitAt(size,31);
   }
   [branch]if(occupied && uv.y*1080.<reach)estimate=float4(c.r-c.g,0,c.b-c.g,1);
  }
 }
 return estimate;
}
