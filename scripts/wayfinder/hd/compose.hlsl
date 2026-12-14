#include "display.hlsli"
#include "font.hlsli"
#include "ink.hlsli"
#include "map.hlsli"
#include "decode.hlsli"
#include "layout.hlsli"

bool nav(float2 uv,out float4 ink){
 ink=0;
 // A pixel can belong to both the centre and a corner viewport.
 // Only choose a viewport once the actual player icon has been located.
 bool middle=all(abs(uv-.5)<float2(.252,.279));
 float2 side=float2(uv.x<.5?1./6.:5./6.,1./6.);
 bool corner=all(abs(uv-side)<float2(.17,.204));
 [branch]if(!middle&&!corner)return false;
 uint w,h,sw,sh;Scene.GetDimensions(sw,sh);float2 scene=float2(sw,sh);

 UI.GetDimensions(w,h);float2 size=float2(w,h);
 float scale=clamp(h/1080.,.8,2.5);
 float2 anchor=0;float width=0;
 bool mini=true;
 [branch]if(middle){
  float2 centre=size*.5+float2(2,-8);
  [branch]if(h==1080&&centerIcon(int2(centre))){
   mini=false;anchor=centre;width=16;
  }else mini=findMap(float2(.5,.5),size,scale,anchor,width)==0;
 }
 [branch]if(mini){
  if(!corner)return false;
  if(!findMap(side,size,scale,anchor,width))return false;
 }
 // Stabilize the central icon under subpixel rasterization and half-pixel drift.
 if(!mini&&h==1080&&abs(width-16)<=2){
  width=16;
  float2 home=size*.5+float2(2,-8);
  if(all(abs(anchor-home)<=float2(2,3)))anchor=home;
 }
 float2 pixel=floor(uv*size)+.5;
 float2 px=(pixel-anchor)/scale;
 float2 limit=min((mini?float2(.16,.155):float2(.24,.255))*size/scale-16,mini?float2(285,143):float2(428,253));
 if(any(abs(px)>limit+14))return false;
 float unit=max(.125,round(width*.25)*.125)*6.4/scale;
#ifndef FULL_LAYOUT
 [branch]if(!mini&&all(limit==float2(428,253))&&abs(unit-3.2)<.0001){
   uint2 tile=uint2((px+float2(448,276))/float2(112,92));
   uint id=tile.y*8+tile.x;
   [branch]if(chroma(scene,240+id)<-.55)return false;
 }
#endif
 [branch]if(!header(scene))return false;
 uint meta;uint4 a,b;
 [branch]if(!readPacket(scene,0,meta,a,b))return false;
 ink=layoutInk(px,limit,unit,scale,meta,a,b);
 return ink.w>0;
}

float4 main(Fragment f):SV_Target{
 float4 color;
 nav(f.packed.zw,color);
 return color;
}
