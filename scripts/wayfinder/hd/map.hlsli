#ifdef AUX
Texture2D<float4> Scene:register(t12);
cbuffer FrameBounds:register(b4){float4 view;}
float mapX(float x){return lerp(view.y,view.z,x);}
#else
Texture2D<float4> Scene:register(t10);
float mapX(float x){return x;}
#endif
Texture2D<float4> UI:register(t11);
struct Fragment {float4 pos:SV_Position;float4 packed:TEXCOORD0;};
float3 tap(int2 p){return UI.Load(int3(p,0)).rgb;}
bool core(int2 p){float3 c=tap(p);return c.b>.11&&min(c.b,c.g)>2.4*c.r && c.g>.58*c.b && c.b>.88*c.g;}
bool rim(int2 p){float3 c=tap(p);return c.r>.12&&c.g>.42*c.r&&min(c.r,c.g)>2*c.b;}

// Fixed 1x UI marker. Bound the search to the icon so another cyan mark
// on the same scanline cannot be mistaken for an extension of its interior.
bool centerIcon(int2 p){
 bool inside=core(p);
 [branch]if(inside)inside=core(p+int2(-5,-1))&&core(p+int2(5,1));
 [branch]if(inside){
  // The common HD icon has a rim at the nominal radius on at least three sides.
  bool l=rim(p-int2(10,0)),r=rim(p+int2(9,0)),t=rim(p-int2(0,6)),b=rim(p+int2(0,5));
  [branch]if(int(l)+int(r)+int(t)+int(b)<3){
   bool left=l||rim(p-int2(8,0))||rim(p-int2(12,0));
   bool right=r||rim(p+int2(7,0))||rim(p+int2(11,0));
   bool top=t||rim(p-int2(0,4))||rim(p-int2(0,8));
   bool bottom=b||rim(p+int2(0,3))||rim(p+int2(0,7));
   inside=int(left)+int(right)+int(top)+int(bottom)>=3;
  }
 }
 return inside;
}

int extent(int2 s,int2 step){
 int dist=0;
 [loop]for(int i=32;i>=1;i>>=1)
   if(core(s+step*(dist+i)))dist+=i;
 return dist;
}
bool locate(float2 base,float scale,out float2 anchor,out float width){
 int2 s=int2(base);anchor=0;width=0;
 int2 y=int2(0,max(2,round(4*scale)));
 bool valid=true;
 [branch] if(!core(s)){
    if(core(s-y*2))s-=y*2;
    else if(core(s-y))s-=y;
    else if(core(s+y))s+=y;
    else if(core(s+y*2))s+=y*2;
    else valid=false;
 }
 [branch]if(valid){
  int l=extent(s,int2(-1,0)),r=extent(s,int2(1,0));
  valid=l+r>=2 && (rim(s-int2(l+1,0))||rim(s-int2(l+2,0))) && (rim(s+int2(r+1,0))||rim(s+int2(r+2,0)));
  [branch]if(valid){
   int t=extent(s,int2(0,-1)),b=extent(s,int2(0,1));
   width=l+r+1;anchor=float2(s)+.5+.5*float2(r-l,b-t);
   valid=b+t+1>=.25*width && b+t+1<=.8*width;
  }
 }
 return valid;
}
#include "channel.hlsli"
// Recognize the hollow blue cross in the 95039 HD UI, including linear UI buffers.
bool blue(int2 p){
 float3 c=tap(p);
 return c.b>.095 && c.b>1.33*c.g && c.b>2.0*c.r && c.g>.105*c.b;
}
bool bluePair(int2 p,int2 dx){return blue(p-dx)&&blue(p+dx);}
bool crossAt(int2 mid,float k){
 int2 dx=int2(round(10*k),0),dy=int2(0,round(5*k));
 if(blue(mid)||!bluePair(mid,dx))return false;
 int2 ex=int2(round(13*k),0),ey=int2(0,round(4*k));
 int n=int(bluePair(mid-ey,ex))+int(bluePair(mid+ey,ex));
 int2 rx=int2(round(8*k),0),ry=int2(0,round(7*k));
 n+=int(bluePair(mid-ry,rx))+int(bluePair(mid+ry,rx));
 return n>=1 && (n>=2 || blue(mid-dy)||blue(mid+dy));
}
// At small UI sizes the turquoise centre can be only one pixel high.
// Probe at its expected location and check both axes for the gold rim.
bool tinyIcon(float2 guess,float expected,out float2 anchor,out float width){
 anchor=0;width=0;
 [loop]for(int j=0;j<3;j++){
  int2 c=int2(guess)+int2(0,j==0?0:j==1?-1:1);
  if(!core(c))continue;
  int l=extent(c,int2(-1,0)),r=extent(c,int2(1,0));
  int t=extent(c,int2(0,-1)),b=extent(c,int2(0,1));
  int dx=1+l+r,dy=1+t+b;
  if(dx<(expected<2?1:2)||abs(dx-expected)>2.25||dy>dx||dy>expected*.65+1)continue;
  int gold=int(rim(c-int2(l+1,0)))+int(rim(c+int2(r+1,0)))+
           int(rim(c-int2(0,t+1)))+int(rim(c+int2(0,b+1)));
  if(gold<2)continue;
  anchor=float2(c)+.5+.5*float2(r-l,b-t);width=expected;
  return true;
 }
 return false;
}
uint findMap(float2 home,float2 size,float scale,out float2 anchor,out float width){
 float2 base=home*size;
 // Reject empty views before testing the full icon outline.
 int2 ic=int2(base);
 int2 iy=int2(0,max(2,round(4*scale)));
 float3 hits=max(max(tap(ic),tap(ic-iy*2)),max(tap(ic-iy),max(tap(ic+iy),tap(ic+iy*2))));
 bool possible=hits.b>.11 && hits.g>.063;
 // SM5 evaluates both sides of &&. Do not scan extents on empty map views.
 anchor=0;width=0;
 uint found=0;
 [branch]if(possible)found=locate(base,scale,anchor,width)?2:0;
 [branch]if(!found){
  bool mini=home.y<.4;
  float f=size.y/1080.;
  [branch]if(size.y<(mini?864.:540.)){
   float2 offset=mini?float2(1,-1):float2(2,-8);
   found=tinyIcon(base+offset*f,(mini?8.:16.)*f,anchor,width)?2:0;
  }
 }
 [branch]if(!found){
  bool mini=home.y<.4;
  float f=size.y/1080.;
  float k=max(.375,round((mini?2.:4.)*f)*.25);
  int2 guess=int2(round(base+float2(2,-8)*k));
  int2 s=int2(base);
  // Some corner layouts keep the original vertical offset.
  int2 shifted=s+int2(0,round(f*(home.x<.5?48:39)));
  int2 dx=int2(round(10*k),0);
  [branch]if(blue(guess-dx)||blue(s-dx)||(mini&&blue(shifted-dx))){
   [loop]for(uint j=0;j<(mini?3u:2u);j++){
    int2 pos=j==0?guess:(j==1?s:shifted);
    if(crossAt(pos,k)){anchor=pos;width=16*k;found=1;break;}
   }
  }
 }
 return found;
}
