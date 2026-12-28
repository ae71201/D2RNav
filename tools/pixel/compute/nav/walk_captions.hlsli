// Walking has no arrows to avoid. A label can share its own line, but
// a group of coincident endpoints must keep a stable top-to-bottom order.
// The last few unused words of the N mirror hold only the prior Y order
// hint: 8 signed sixteenths in 4 words per layout, plus a continuity seal.
// The two publisher lanes own disjoint mirror and scratch ranges.
void placeWalkCaptions(Guide g,uint n,uint viewID,float2 limit){
 if(!n)return;
 uint tab=16u*viewID,work=64u+viewID*32u;
 uint tile=walkTile(5u),at=236u+(viewID-1u)*8u;
 bool cache=n>1u&&tileUsed[5]<=192u;
 bool prior=cache&&priorOk==N_CONTINUOUS&&!skipHistory;
 uint tick=env[49].z;
 uint key=p3Hash(p3Hash(walkSignature(),g.valid|(viewID<<8u)),asuint(limit.x));
 uint hash=p3Hash(key,tick-1u);
 [branch]if(prior){
  [loop]for(uint j=0u;j<n;j+=2u){
   uint pair=bins[tile].words[at+(j>>1u)];
   hash=p3Hash(hash,pair);
   lookup[work+j].w=pair&65535u;
   lookup[work+j+1u].w=pair>>16u;
  }
  prior=hash==bins[tile].words[at+4u];
 }
 [loop]for(uint i=0u;i<n;i++){
  float2 end=asfloat(lookup[tab+i].xy);
  uint f=lookup[tab+8u+i].w;
  float w=reserveWidth(f),h=reserveHeight(f);
  // The anchor varies continuously as the last vertex becomes visible.
  // Slide below a nearby goal and inwards at the rim, without a pin flip.
  float x=clamp(end.x,-limit.x+w+20.,limit.x-w-20.);
  float y=clamp(end.y+(h+10.)*saturate((limit.x-abs(end.x))/(w+24.)),h+14.-limit.y,limit.y-h-14.);
  float last=prior?float(int(lookup[work+i].w<<16u)>>16)/16.:y;
  float order=clamp(last,y-42.,y+42.);
  // The rim can push several rows past the same clamp. Break ties by
  // their original signed Y, so the stack doesn't reshuffle on the next tick.
  uint tie=prior?((lookup[work+i].w^0x8000u)>>1u):(f&255u);
  uint sortKey=(uint(int(round(order*16.))+8192)<<18u)|(tie<<3u)|i;
  lookup[work+i]=uint4(asuint(float3(x,y,w)),sortKey);
 }
 // Stable unique permutation: a repeated target id still has its own slot.
 [loop]for(uint j=0u;j<n;j++){
  uint rank=0u;
  [loop]for(uint k=0u;k<n;k++)rank+=uint(lookup[work+k].w<lookup[work+j].w);
  lookup[work+8u+rank].x=j;
 }
 // Project the requested positions from both directions. Equal weighting
 // centres the stack. The second bound keeps all rows inside the same rim.
 [unroll]for(uint pass=0u;pass<2u;pass++){
  float signY=pass?-1.:1.;
  [loop]for(uint j=0u;j<n;j++){
   uint i=lookup[work+8u+(pass?n-1u-j:j)].x;
   float3 a=asfloat(lookup[work+i].xyz);
   float2 pos=float2(signY*a.y,17.-limit.y);
   [loop]for(uint k=0u;k<j;k++){
    uint other=lookup[work+8u+(pass?n-1u-k:k)].x;
    float3 b=asfloat(lookup[work+other].xyz);
    // Release the separation gradually when labels move horizontally apart.
    float gap=min(34.,a.z+b.z+39.-abs(a.x-b.x));
    if(gap>0.)pos=max(pos,asfloat(lookup[work+16u+other].xy)+gap);
   }
   lookup[work+16u+i].xy=asuint(pos);
   if(!pass)lookup[work+16u+i].zw=asuint(pos);
   else{
    float2 down=asfloat(lookup[work+16u+i].zw);
    float y=clamp(.5*(down.x-pos.x),down.y,-pos.y);
    lookup[tab+8u+i].xyz=asuint(float3(a.x,y,a.z));
   }
  }
 }
 [branch]if(cache){
  uint stamp=p3Hash(key,tick);
  [loop]for(uint j=0u;j<n;j+=2u){
   int a=int(round(asfloat(lookup[tab+8u+j].y)*16.));
   int b=j+1u<n?int(round(asfloat(lookup[tab+9u+j].y)*16.)):0;
   uint pair=(uint(a)&65535u)|(uint(b)<<16u);
   bins[tile].words[at+(j>>1u)]=pair;
   stamp=p3Hash(stamp,pair);
  }
  bins[tile].words[at+4u]=stamp;
 }
}
