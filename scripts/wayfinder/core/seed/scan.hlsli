static const uint camps[40]={52954170u,55378894u,55378950u,55706668u,57148378u,58197130u,59245690u,59573102u,59573158u,59900876u,60621694u,60949684u,61670470u,61867146u,63374474u,64488650u,64619700u,64815902u,67044490u,67241204u,68158666u,68485918u,69665994u,70911220u,71107422u,72352874u,73336010u,73728878u,74056652u,74777438u,75105428u,75826190u,75826246u,76153964u,77530218u,78578810u,80020398u,80020454u,80348172u,82773018u};
groupshared uint landmarkIndex,gridFromTown,actIndex,nearestRank,gridHash,ready,matching;
groupshared float2 phase;
groupshared int2 alternate;
// Transform a vector, avoiding loss of precision from two large absolute positions.
// Project height back onto the isometric ground plane.
float2 rankDelta(uint k){
 if(gridFromTown){
   float3 p=lights[k].xyz;
   float3 w=p.x*cam[9].xyz+p.y*cam[10].xyz+p.z*cam[11].xyz+cam[12].xyz;
   float2 base=gridFromTown==4?float2(10095,10085):float2(10195,10045);
   return (w.xz-1.22474487*w.y-base)*.1;
 }
 uint a=lightOffset(actIndex&65535);
 float3 v=lights[k].xyz-lights[a].xyz;
 float3 d=v.x*cam[9].xyz+v.y*cam[10].xyz+v.z*cam[11].xyz;
 float tag=lights[a+1].w;
 float2 centre=tag==176.625?float2(0,10):tag==175.625?float2(0,0):float2(1,1);
 return (d.xz-1.22474487*d.y+centre)*.1;
}
groupshared uint floors,firstFloor,ranked,observed;
uint orient(uint2 tile){
 uint p=(tile.x&7)+8*(tile.y&7);
 return p==58?0:p==46?1:p==2?2:p==20?3:4;
}
uint occupancy(uint2 t){return (t.x&63)|((t.y&63)<<6);}
groupshared uint nowAct,actorIndex;

// Seed anchors compete by tile type. Location evidence must instead be
// collected independently at the player's position, before the cache check.
groupshared uint sceneActs,siteIndex;
// Each group is a bit set indexed by act (1..5). Keep all conflicts until
// the scan barrier, including equal-distance lamps from different acts.
static const uint ACT_BITS=62u, SITE_SHIFT=6, CLOSE_SITE_SHIFT=12, CLOSE_TOWN_SHIFT=18, FIX_SHIFT=24;
uint siteAct(float r,int2 p){
 uint a=uint(r-304.625);
 // The desert waypoint is reused in the Act V event area.
 return a==2&&inside(p,int2(20000,8500),int2(400,400))?5:a;
}
float sceneRange(float2 p){
#ifdef NAV_DIRECT
 if(abs(cam[11].y)<.025)return 65535.;
 float2 hero=cameraPlayer(cam[12].xyz,cam[11].xyz);
#else
 float2 hero=cam[12].xz;
 if(abs(cam[11].y)>.025)hero-=cam[11].xz*(cam[12].y/cam[11].y);
 hero*=.5;
#endif
 float2 d=abs(p-hero);
 return max(d.x,d.y);
}
void observeAct(uint i,float r,float2 p){
 float dist=sceneRange(p);
 if(r>=305.625){
  if(dist>64)return;
  uint bit=1u<<siteAct(r,int2(p));
  InterlockedOr(sceneActs,(bit<<SITE_SHIFT)|(dist<=16?bit<<CLOSE_SITE_SHIFT:0));
  InterlockedMin(siteIndex,(uint(dist*64)<<16)|i);
 }else if(dist<=160){
  uint a=r==48.625?1:r<200?uint(r)-171:r<300?max(2u,uint(r)-223):uint(r-299.625);
  uint bit=1u<<a;
  InterlockedOr(sceneActs,bit|(dist<=16?bit<<CLOSE_TOWN_SHIFT:0));
 }
}
