// Walking is a separate Map-only producer. Never repurpose physical pins:
// their ids, arrival state, geometry proof and door tests are still authoritative.
// Three spare second-plane tiles share the existing N owner and lighting fence.
// The graph is read only when changing cells; hot frames read just path prefixes.
uint walkTile(uint k){uint pitch=layout[1].y;return slot(2u,k,layout[0].x*layout[0].y,pitch);}
uint walkSignature(){return p3Hash(p3Hash(packet[21]^0x57414c37u,packet[1]),packet[23]);}
int2 walkLocalCell(int2 local){
 int2 cell=clamp((local-walkBase)/walkPitch,0,int2(walkWidth,walkHeight)-1);
 return packet[23]==75u?walkDockCell(local,cell):cell;
}
uint walkHome(int2 p){
 uint home=walkIndex(walkLocalCell(p));
 // The Arcane Sanctuary can transfer between disconnected platforms
 // within a single room. Do not reuse a pre-transfer direction there.
 if(any(uint2(p-walkBase)>=uint2(walkPitch*int2(walkWidth,walkHeight))))home|=0x80000000u;
 if(packet[23]-90u<2u)home=walkDungeonHome(p,home&1023u)|(home&0x80000000u);
 if(packet[23]==74u)home|=uint((p.x%60)/5+12*((p.y%60)/5))<<10;
 return home;
}
// A forest route depends on the entrance, exit or waypoint at the start.
// Carry the kind in the signed cache record so a hot hit need not load N6.
uint walkForestStart(uint kind){
 int2 p=unpack(packet[11])-unpack(packet[24]);
 return forestStartKey(kind,p-walkLocalCell(p)*160);
}
bool localPassages(){
 uint mask=(packet[9]>>8u)&255u;
 return (packet[23]-90u<2u&&mask<4u)||(packet[23]-76u<3u&&mask<64u);
}
int2 localStart(int2 p){return walkBase+walkLocalCell(p)*walkPitch+walkPitch/2;}
uint walkLength(uint s){return (cells[856u+(s>>2)]>>((s&3u)*8u))&255u;}
uint walkStride(uint mask){return 56u/max(1u,countbits(mask));}
uint walkStart(uint mask,uint lane,uint stride){
 return 800u+countbits(mask&((1u<<lane)-1u))*stride;
}
uint walkHeader(uint key,uint shape,uint pitch,uint base,uint variant){
 return p3Hash(p3Hash(p3Hash(p3Hash(key,shape),pitch),base),variant);
}
// Scene proof already covers seed, area, origin, extent, mask, target
// coordinates and IDs. Retire the seals only; the payload is never read
// without a matching seal. Native light indices always take priority.
void walkDiscard(){
 uint a=walkTile(6u),c=walkTile(8u);
 if(used(counts[a])<=192u&&bins[a].words[196]){
  bins[a].words[196]=0u;
  bins[a].words[197]=0u;
 }
 if(used(counts[c])<=192u&&bins[c].words[251])bins[c].words[251]=0u;
}
bool walkRestore(){
 uint a=walkTile(6u),b=walkTile(7u),c=walkTile(8u);
 if(used(counts[a])>192u)return false;
 uint shape=bins[a].words[192],pitch=bins[a].words[193],base=bins[a].words[194],variant=bins[a].words[195];
 uint h=walkHeader(walkSignature(),shape,pitch,base,variant);
 uint w=shape&255u,y=shape>>8;
 if(bins[a].words[196]!=h||!w||!y||y>255u||w*y>768u||any(unpack(pitch)<=0))return false;
 walkWidth=w;walkHeight=y;walkPitch=unpack(pitch);walkBase=int2(int(base<<16)>>16,int(base)>>16);walkVariant=variant;
 uint home=walkHome(person-unpack(packet[24]));
 if(used(counts[c])<=192u){
  uint q=p3Hash(h,home);
  cells[856]=bins[c].words[248];cells[857]=bins[c].words[249];
  q=p3Hash(p3Hash(q,cells[856]),cells[857]);
  uint info=bins[c].words[250],total=info&63u;
  uint compressed=(info>>8u)&63u;
  int2 p=(person-unpack(packet[24]))%walkPitch;
  uint r=cells[857];
  bool same=all(p>=int2(r&127u,(r>>7u)&127u))&&all(p<=int2((r>>14u)&127u,(r>>21u)&127u));
  bool accept=(!compressed||same||localPassages());
  if(packet[23]-76u<3u)accept=((info>>15u)&255u)==walkForestStart((info>>23u)&255u);
  if(total<=56u&&accept){
   [loop]for(uint i=0;i<total;i+=stepOnce){
    uint p=bins[c].words[192u+i];cells[800u+i]=p;q=p3Hash(q,p);
   }
   if(p3Hash(q,info)==bins[c].words[251]){
    cells[859]=compressed;
    if(compressed&&!localPassages())cells[857]=(info>>16u)&255u;
    walkReady=2u;
    return true;
   }
  }
 }
 uint words=portalWords(w*y,variant);
 if(words>96u)return false;
 if(words>48u&&used(counts[b])>192u)return false;
 [loop]for(uint i=0;i<words;i+=stepOnce){
  uint v=bins[i<48u?a:b].words[198u+i%48u];walkGrid[i]=v;h=p3Hash(h,v);
 }
 if(h!=bins[a].words[197])return false;
 walkReady=1u;
 return true;
}
void walkSave(uint home,uint total){
 uint a=walkTile(6u),b=walkTile(7u),c=walkTile(8u);
 uint shape=walkWidth|(walkHeight<<8),pitch=pack(walkPitch),base=(uint(walkBase.x)&65535u)|(uint(walkBase.y)<<16);
 uint h=walkHeader(walkSignature(),shape,pitch,base,walkVariant);
 if(used(counts[a])>192u)return;
 if(walkReady!=1u){
  bins[a].words[192]=shape;bins[a].words[193]=pitch;bins[a].words[194]=base;
  bins[a].words[195]=walkVariant;
  bins[a].words[197]=0u;
  uint g=h,words=portalWords(walkWidth*walkHeight,walkVariant);
  if(words<=96u&&(words<=48u||used(counts[b])<=192u)){
   [loop]for(uint i=0;i<words;i+=stepOnce){
    uint v=walkGrid[i];bins[i<48u?a:b].words[198u+i%48u]=v;g=p3Hash(g,v);
   }
   bins[a].words[197]=g;
  }
  bins[a].words[196]=h;
 }
 if(used(counts[c])<=192u){
  bool regions=cells[859]&&!localPassages();
  uint meta=regions?cells[858]:cells[857];
  uint info=total|(cells[859]?0x80000000u|(cells[859]<<8u)|(regions?(cells[857]&255u)<<16u:0u):0u);
  if(packet[23]-76u<3u){
   uint i=home&1023u;
   uint kind=(walkGrid[2u+(i>>2u)]>>(8u*(i&3u)))&255u;
   info|=(kind<<23u)|((localPassages()?cells[25]:walkForestStart(kind))<<15u);
  }
  uint q=p3Hash(p3Hash(p3Hash(h,home),cells[856]),meta);
  [loop]for(uint i=0;i<total;i+=stepOnce){
   uint p=cells[800u+i];bins[c].words[192u+i]=p;q=p3Hash(q,p);
  }
  bins[c].words[248]=cells[856];bins[c].words[249]=meta;
  bins[c].words[250]=info;bins[c].words[251]=p3Hash(q,info);
 }
}
// A boundary target can lie outside the layout. Snap just its graph endpoint.
// Distances to occupied rectangles avoid bias at the ends of non-square rooms.
uint walkNearest(int2 p){
 uint node=walkIndex(walkLocalCell(p));
 if(walkBits(node)||walkWidth*walkHeight==1u)return node;
 uint best=0xffffffffu;
 [loop]for(uint i=0u;i<walkWidth*walkHeight;i+=stepOnce){
  if(!walkBits(i))continue;
  int2 delta=p-walkBase-walkXY(i)*walkPitch;
  delta-=clamp(delta,0,walkPitch-1);
  uint d=uint(dot(delta,delta));
  if(d<best){best=d;node=i;}
 }
 return node;
}
// Each destination has one lane. Reuse 128 of the dead town rows per lane:
// x stores 8 four-bit directions, y/z store 3 ten-bit room ids each.
// The tables are disjoint even on Wave32 and no dynamic vector index is used.
void walkEnqueue(uint block,uint at,uint v){
 uint i=block+((at/3u)&127u);
 uint shift=(at%3u)*10u;
 if(at<384u)lookup[i].y=(shift?lookup[i].y:0u)|(v<<shift);
 else lookup[i].z=(shift?lookup[i].z:0u)|(v<<shift);
}
uint walkDirection(uint block,uint v){
 return (lookup[block+(v>>3)].x>>((v&7u)*4u))&15u;
}
uint walkNeighbor(uint v,uint bit){
 return v+(bit==1u?0xffffffffu:bit==2u?1u:bit==4u?walkWidth:0u-walkWidth);
}
bool walkPropagate(uint block,uint goal,uint player){
 if(goal==player)return true;
 uint size=walkWidth*walkHeight;
 [loop]for(uint i=0u;i<(size+7u)/8u;i+=stepOnce)lookup[block+i].x=0;
 walkEnqueue(block,0,goal);
 lookup[block+(goal>>3)].x=15u<<((goal&7u)*4u);
 uint tail=1u;
 [loop]for(uint head=0u;head<tail&&head<size;head+=stepOnce){
  uint i=block+((head/3u)&127u);
  uint v=((head<384u?lookup[i].y:lookup[i].z)>>((head%3u)*10u))&1023u;
  uint links=walkBits(v);
  // Visit +X,+Y,-X,-Y in the same order as the offline prototype.
  [unroll]for(uint j=0u;j<4u;j++){
   uint bit=maskFor((j+2u)&3u);
   if(!(links&bit))continue;
   uint next=walkNeighbor(v,bit),back=maskFor(j);
   if(next>=size||walkDirection(block,next)||!(walkBits(next)&back))continue;
   lookup[block+(next>>3)].x|=back<<((next&7u)*4u);
   if(next==player)return true;
   walkEnqueue(block,tail++,next);
  }
 }
 return false;
}
#include "walk_doors.hlsli"
int2 walkDoor(int2 from,int2 to){
 bool side=from.x!=to.x;
 int tangent=(side?walkPitch.y:walkPitch.x)/2;
 tangent=walkMazeTangent(area,from,to,tangent);
 tangent=walkFixedTangent(area,from,to,tangent);
 tangent=walkOutdoorTangent(area,from,to,tangent);
 int2 p=walkBase+from*walkPitch;
 int2 crossing=p+(side?int2(to.x<from.x?-1:walkPitch.x,tangent):int2(tangent,to.y<from.y?-1:walkPitch.y));
 return area==75u?walkDockDoor(crossing):crossing;
}
#include "walk_channels.hlsli"
#include "walk_dungeon.hlsli"
#include "walk_forest.hlsli"
// Stage each local route independently. When long and short paths share
// a map, reserve a fair prefix first and lend unused pairs to the others.
uint localPath(uint lane,int2 dest,uint start,uint capacity){
 uint len;
 [branch]if(area-76u<3u)len=walkForestPath(lane,dest,start,capacity);
 else len=walkDungeonPath(lane*128u,cells[776],dest,start,capacity);
 uint n=0u;
 int2 prev=localStart(person-orig);
 [loop]for(uint i=0u;i<(len&127u);i++){
  int2 p=unpack(cells[start+i]);
  // A boundary step can be longer than a signed byte. Splitting it
  // preserves the original line without wrapping or using the sentinel.
  if(any(abs(p-prev)>127)){
   int2 mid=(prev+p)/2;
   if(any(abs(p-mid)>127)||any(abs(mid-prev)>127))return (n+1u)>>1u;
   passagePush(start,n,prev,mid);
  }
  passagePush(start,n,prev,p);
 }
 return (len&128u)|((n+1u)>>1u);
}
uint walkPath(uint block,uint root,int2 dest,uint start,uint capacity){
 uint goal=walkNearest(dest);
 if(!walkPropagate(block,goal,root))return 0;
 uint n=0u,v=root;
 int2 prev=walkXY(root),lastDir=0;
 [loop]for(uint k=0u;v!=goal&&k<768u;k+=stepOnce){
  v=walkNeighbor(v,walkDirection(block,v));
  int2 next=walkXY(v);
  if(!n&&area==74u){
   int2 pad;
   if(walkFixedTransfer(prev,next,pad)){cells[start]=pack(pad);return 1u;}
  }
  int2 d=next-prev,p=walkDoor(prev,next);
  // Preserve the player's first crossing. Only collapse collinear doors.
  if(n>=2u&&all(d==lastDir)){
   int2 a=unpack(cells[start+n-2u]),b=unpack(cells[start+n-1u]);
   if((d.x&&a.y==b.y&&b.y==p.y)||(d.y&&a.x==b.x&&b.x==p.x))n--;
  }
  if(n==capacity)return n;
  cells[start+n++]=pack(max(p,0));
  prev=next;lastDir=d;
 }
 if(n==capacity)return n;

 cells[start+n++]=pack(dest);
 return n|128u;
}
// Geometry is generated just once per layout. On a room change, share the
// resident graph, propagate from the targets and refresh only the path block.
void walkPrepare(){
 if(!((packet[9]>>8)&255u)||packet[20]!=0x57460103u){
  walkDiscard();cells[856]=cells[857]=cells[859]=0u;walkReady=2u;return;
 }
 if(walkReady==2u)return;
 area=packet[23];game=packet[1];orig=unpack(packet[24]);span=unpack(packet[25]);
 if(!walkWidth){
  if(!walkFixed())walkOutdoor();
 }
 cells[856]=cells[857]=cells[859]=0u;
 if(!walkWidth){walkDiscard();walkReady=2u;return;}
 cells[776]=walkNearest(person-orig);
 passagePrepare((packet[9]>>8u)&255u);
}
void walkSolve(uint lane){
 uint mask=(packet[9]>>8u)&255u;
 uint stride=walkStride(mask);
 bool local=localPassages();
 uint capacity=packet[23]-90u<2u?48u:32u;
 if(local&&packet[23]-76u<3u)forestBuild(lane,mask);
 bool interiors=cells[790]!=0u;
 if(interiors){
  // Five physical targets at most. Reuse the same three propagation
  // lanes for the second batch without evicting already staged points.
  [loop]for(uint base=0u;base<5u&&(mask>>base);base+=3u){
   uint active=(mask>>base)&7u;
   passageBuild(lane,active,base);
   if(!lane){
    if(!base)cells[858]=passageRegion();
    uint found=uint(cells[780]!=0xffffffffu)|(uint(cells[781]!=0xffffffffu)<<1u)|(uint(cells[782]!=0xffffffffu)<<2u);
    cells[859]|=(active&found)<<base;
   }
   GroupMemoryBarrierWithGroupSync();
   uint slotIndex=base+lane;
   if(lane<3u&&(cells[859]&(1u<<slotIndex)))
    cells[768u+slotIndex]=passagePath(lane,slotIndex,walkStart(mask,slotIndex,stride),stride);
   GroupMemoryBarrierWithGroupSync();
  }
 }
 if(lane<8u&&!(cells[859]&(1u<<lane))){
  stepOnce=mapStep;
  area=packet[23];orig=unpack(packet[24]);person=unpack(packet[11]);
  uint length=0u;
  if(mask&(1u<<lane)){
   int2 goal=unpack(packet[28u+lane]);
   if(local)length=localPath(lane,goal,576u+lane*capacity,capacity);
   else length=walkPath(lane*128u,cells[776],goal,walkStart(mask,lane,stride),stride);
  }
  cells[768u+lane]=length;
 }
 GroupMemoryBarrierWithGroupSync();
 if(!lane){
  uint n=0u,spare=56u;
  if(local){
   cells[859]=mask;
   [unroll]for(uint i=0u;i<8u;i++)spare-=min(stride,cells[768u+i]&127u);
  }
  [loop]for(uint s=0;s<8u;s+=stepOnce){
   uint length=cells[768u+s];
   if(local&&(length&127u)>stride){
    uint extra=min(spare,(length&127u)-stride);
    spare-=extra;
    if((length&127u)>stride+extra)length=stride+extra;
   }
   cells[856u+(s>>2)]|=length<<((s&3u)*8u);
   uint start=local?576u+s*capacity:walkStart(mask,s,stride);
   [loop]for(uint i=0u;i<(length&127u);i+=stepOnce)cells[800u+n++]=cells[start+i];
  }
  walkSave(walkHome(person-orig),n);
 }
 GroupMemoryBarrierWithGroupSync();
}
