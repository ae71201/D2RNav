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
