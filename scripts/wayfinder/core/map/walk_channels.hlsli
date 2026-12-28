// The atlas is immutable. Only the current layout is expanded, on a path
// miss, in retired seed scratch. No terrain buffer survives a dispatch.
// cells: [0,210) room descriptors; [210,274) active room IDs;
// [280,696) paired cross-sections; [776,792) solver control.
// lookup: [0,1024) nodes; [1024,1152) two sets of 64 reachability masks.
uint passageKind(uint v){
 if(walkVariant==PORTAL_MAZE)return portalKind(v);
 uint2 p=uint2(walkXY(v));
 uint i=p.x==0u?1u-p.y:2u+p.y;
 return PORTAL_PALACE+8u*(packet[23]-51u)+2u*i+((walkVariant>>(16u+i))&1u);
}
uint passageRecord(uint v){
 uint kind=passageKind(v);
 if(kind>=2u*portalRoomCount)return 0u;
 uint at=(portalRoom[kind>>1u]>>((kind&1u)*16u))&65535u;
 if(!at||at>=4u*(portalBoxCount-1u))return 0u;
 uint header=(portalBox[at>>2u]>>((at&3u)*8u))&255u;
 // Low 16 bits: byte cursor. Bits 16..17: interval dictionary.
 // Keep the original count field for the node allocation pass.
 return (at+1u)|((header>>6u)<<16u)|(((header&63u)+1u)<<20u);
}
uint passageAxis(uint raw,uint bank){
 uint code=raw&255u;
 if(code<64u)return (code<<8u)|((raw>>8u)&255u);
 uint i=bank+(code-64u);
 return (portalSpan[min(i>>1u,portalSpanCount-1u)]>>((i&1u)*16u))&16383u;
}
uint passageBox(inout uint at,uint bank){
 // Read at most four bytes, possibly across a word boundary. The last
 // word is padding, so both loads stay in range even at the final box.
 uint k=min(at>>2u,portalBoxCount-2u),shift=(at&3u)*8u;
 uint raw=portalBox[k]>>shift;
 if(shift)raw|=portalBox[k+1u]<<(32u-shift);
 uint dx=1u+uint((raw&255u)<64u);
 uint other=raw>>(8u*dx);
 at+=dx+1u+uint((other&255u)<64u);
 uint x=passageAxis(raw,bank),y=passageAxis(other,bank);
 return (x&127u)|((y&127u)<<7u)|((x>>7u)<<14u)|((y>>7u)<<21u);
}
int4 passageBounds(uint word){
 return int4(word&127u,(word>>7u)&127u,(word>>14u)&127u,(word>>21u)&127u);
}
bool passageInside(int4 r,int2 p){return all(p>=r.xy)&&all(p<=r.zw);}
uint passageDistance(int4 r,int2 p){
 int2 d=p-clamp(p,r.xy,r.zw);
 return uint(dot(d,d));
}
int2 passageOrigin(uint v){return walkXY(v)*walkPitch;}
bool passagePair(uint id){
 return id-34u<3u||id==51u||id==92u||id==113u||id==115u||id==118u;
}
int2 passagePort(uint v,uint j){
 uint id=packet[23],dir=j>>1u;
 int2 from=walkXY(v);
 int2 to=walkXY(walkNeighbor(v,1u<<dir));
 int length=dir<2u?walkPitch.y:walkPitch.x;
 int t=id==92u?20:walkMazeTangent(id,from,to,length/2);
 if(id-51u<4u)t=walkFixedTangent(id,from,to,t);
 if(j&1u){
  // Palace 357 file 1 has a wall between the two eastern approaches.
  bool rear=id==51u&&from.x==1&&dir>=2u&&(walkVariant&(1u<<19u));
  t=rear||id==113u||id==115u||id==118u?62:40;
 }
 return dir<2u?int2(dir?walkPitch.x-1:0,t):int2(t,dir==2u?walkPitch.y-1:0);
}
// One bit per local box. Only rooms with more than 32 boxes need a
// second mask. Their actual node ranges are dense, without 32-lane padding.
void passagePrepare(uint mask){
 cells[790]=0u;
 if(!portalActive()||(mask&~31u)||walkWidth*walkHeight>210u)return;
 // A synthetic or late landing can point outside any generated room.
 // Such a route cannot share the player's room-relative delta encoding.
 int2 p=unpack(packet[11])-unpack(packet[24]);
 if(any(uint2(p)>=uint2(walkPitch*int2(walkWidth,walkHeight)))||
    walkIndex(p/walkPitch)!=cells[776])return;
 uint n=0u,m=0u,count=0u;
 [loop]for(uint v=0u;v<walkWidth*walkHeight;v+=stepOnce){
  cells[v]=0u;
  if(!walkBits(v)&&walkWidth*walkHeight>1u)continue;
  uint size=(passageRecord(v)>>20u)&127u;
  if(!size||size>64u||n+size>1024u||m+1u+uint(size>32u)>64u||count>=52u)return;
  cells[v]=n|(size<<10u)|(m<<17u)|(count<<23u);
  cells[210u+count++]=v;
  n+=size;
  m+=1u+uint(size>32u);
 }
 if(!cells[cells[776]])return;
 cells[790]=n;
 cells[791]=count;
}
// Distance-minimum roots also handle points outside the retained passages.
// Selecting the first tied rectangle matches the offline approach test.
void passageLoad(uint slot){
 if(slot>=cells[791])return;
 uint v=cells[210u+slot],d=cells[v],base=d&1023u;
 uint record=passageRecord(v),n=(d>>10u)&127u;
 uint at=record&65535u,bank=((record>>16u)&3u)*192u;
 [loop]for(uint k=0u;k<n;k++){
  uint id=base+k;
  uint bits=passageBox(at,bank);
  lookup[id]=uint4(bits,v|(base<<8u),0u,0u);
 }
}
void passagePorts(uint i,uint mask,uint offset){
 if(i>=cells[790])return;
 uint v=lookup[i].y&255u,d=cells[v];
 int4 box=passageBounds(lookup[i].x);
 int2 origin=passageOrigin(v);
 int2 p=unpack(packet[11])-unpack(packet[24])-origin;
 if(v==cells[776])InterlockedMin(cells[784],(passageDistance(box,p)<<10u)|i);
 [unroll]for(uint g=0u;g<3u;g++){
  if(mask&(1u<<g)){
   int2 dest=unpack(packet[28u+offset+g])-origin;
   // The monastery gate lies on the outer boundary, one subtile
   // outside the last generated cell. Prefer the actual destination room.
   bool own=all(uint2(dest)<uint2(walkPitch));
   if(own||(all(dest>=-1)&&all(dest<=walkPitch)))
    InterlockedMin(cells[785u+g],(own?0u:0x80000000u)|(passageDistance(box,dest)<<10u)|i);
  }
 }
 uint portCount=passagePair(packet[23])?8u:4u;
 [loop]for(uint z=0u;z<portCount;z++){
  uint j=portCount==8u?z:2u*z;
  if((walkBits(v)&(1u<<(j>>1u)))&&passageInside(box,passagePort(v,j)))
   InterlockedMin(cells[280u+8u*(d>>23u)+j],i);
 }
}
struct Passage {
 uint2 adjacent;
 uint2 across;
 uint first,local,row,other;
 uint live,repeat;
 uint3 next;
 bool source;
};
Passage passageEdges(uint i,uint mask,uint offset){
 Passage r=(Passage)0;
 if(i>=cells[790])return r;
 uint v=lookup[i].y&255u,d=cells[v],n=(d>>10u)&127u;
 r.first=d&1023u;
 r.local=i-r.first;
 r.row=(d>>17u)&63u;
 r.other=r.row+uint(n>32u);
 int4 box=passageBounds(lookup[i].x);
 [loop]for(uint k=0u;k<n;k++){
  int4 peer=passageBounds(lookup[r.first+k].x);
  if(all(peer.xy<=box.zw)&&all(box.xy<=peer.zw)){
   if(k<32u)r.adjacent.x|=1u<<k;
   else r.adjacent.y|=1u<<(k-32u);
  }
 }
 uint a=8192u,b=8192u;
 [unroll]for(uint j=0u;j<8u;j++){
  if(cells[280u+8u*(d>>23u)+j]==i){
   uint nb=walkNeighbor(v,1u<<(j>>1u));
   if(nb>=walkWidth*walkHeight||!cells[min(nb,209u)])continue;
   uint peer=cells[280u+8u*(cells[min(nb,209u)]>>23u)+(j^2u)];
   if(peer>=1024u)continue;
   uint edge=(peer<<3u)|j;
   if(a==8192u)a=edge;
   else if(b==8192u)b=edge;
  }
 }
 lookup[i].w=a|(b<<16u);
 r.across=uint2(a,b);
 int2 origin=passageOrigin(v);
 r.source=(v==cells[776]&&passageInside(box,unpack(packet[11])-unpack(packet[24])-origin))||
           (cells[784]&1023u)==i;
 r.next=127u;
 [unroll]for(uint g=0u;g<3u;g++){
  if((mask&(1u<<g))&&cells[785u+g]!=0xffffffffu&&((cells[785u+g]&1023u)==i||
       passageInside(box,unpack(packet[28u+offset+g])-origin))){
   r.next[g]=66u;
   r.live|=1u<<g;
  }
 }
 return r;
}
uint3 passageAcross(uint src,uint link){
 uint i=min(link>>3u,1023u);
 uint d=cells[lookup[i].y&255u];
 uint k=i-(d&1023u);
 uint row=((d>>17u)&63u)+(k>>5u);
 return (lookup[src+row].xyz>>(k&31u))&1u;
}
uint passageNext(uint prior,uint a,uint b,uint c,uint d){
 if(prior!=127u)return prior;
 return a?uint(firstbitlow(a)):b?32u+uint(firstbitlow(b)):c?64u:d?65u:127u;
}
// Ping-pong masks hold the previous generation. Publish each discovery
// twice, once to each set, and terminate uniformly at all active sources.
void passageStep(inout Passage r,uint i,uint src,uint dst,uint depth,uint mask){
 if(i>=cells[790]||(r.live==mask&&!r.repeat&&depth))return;
 uint added=0u;
 if(r.live!=mask){
  uint3 a=lookup[src+r.row].xyz&r.adjacent.x;
  uint3 b=lookup[src+r.other].xyz&r.adjacent.y;
  uint3 c=0u,d=0u;
  if(r.across.x<8192u)c=passageAcross(src,r.across.x);
  if(r.across.y<8192u)d=passageAcross(src,r.across.y);
  r.next.x=passageNext(r.next.x,a.x,b.x,c.x,d.x);
  r.next.y=passageNext(r.next.y,a.y,b.y,c.y,d.y);
  r.next.z=passageNext(r.next.z,a.z,b.z,c.z,d.z);
  uint have=uint(r.next.x!=127u)|(uint(r.next.y!=127u)<<1u)|(uint(r.next.z!=127u)<<2u);
  added=have&~r.live&mask;
  r.live|=added;
 }
 if(!depth)added=r.live;
 uint send=added|r.repeat;
 r.repeat=added;
 uint row=dst+r.row+(r.local>>5u),bit=1u<<(r.local&31u);
 if(send&1u)InterlockedOr(lookup[row].x,bit);
 if(send&2u)InterlockedOr(lookup[row].y,bit);
 if(send&4u)InterlockedOr(lookup[row].z,bit);
 if(r.source&&send){
  uint key=depth*1024u+i;
  if(added&1u)InterlockedMin(cells[780],key);
  if(added&2u)InterlockedMin(cells[781],key);
  if(added&4u)InterlockedMin(cells[782],key);
  InterlockedOr(lookup[dst].w,send);
 }
}
uint passageFinish(Passage r){
 return r.next.x|(r.next.y<<7u)|(r.next.z<<14u);
}
void passageBuild(uint lane,uint mask,uint offset){
 if(lane<416u)cells[280u+lane]=1024u;
 if(lane<128u)lookup[1024u+lane]=0u;
 if(lane<8u)cells[780u+lane]=0xffffffffu;
 if(!offset)passageLoad(lane);
 GroupMemoryBarrierWithGroupSync();
 passagePorts(lane,mask,offset);
 if(cells[790]>512u)passagePorts(lane+512u,mask,offset);
 GroupMemoryBarrierWithGroupSync();
 Passage first=passageEdges(lane,mask,offset);
 Passage second=(Passage)0;
 if(cells[790]>512u)second=passageEdges(lane+512u,mask,offset);
 GroupMemoryBarrierWithGroupSync();
 [loop]for(uint depth=0u;depth<160u;depth++){
  uint src=1024u+64u*(depth&1u),dst=src^64u;
  if((lookup[src].w&mask)==mask)break;
  passageStep(first,lane,src,dst,depth,mask);
  if(cells[790]>512u)passageStep(second,lane+512u,src,dst,depth,mask);
  GroupMemoryBarrierWithGroupSync();
 }
 lookup[lane].z=passageFinish(first);
 if(lane+512u<cells[790])lookup[lane+512u].z=passageFinish(second);
 GroupMemoryBarrierWithGroupSync();
}

// Reuse a path only while the set of starting boxes is unchanged. Off
// the retained network the clamped approach depends on the exact subtile.
uint passageRegion(){
 uint v=cells[776],d=cells[v];
 int2 p=unpack(packet[11])-unpack(packet[24])-passageOrigin(v);
 int2 lo=0,hi=walkPitch-1;
 bool insideAny=false;
 [loop]for(uint j=0u;j<((d>>10u)&127u);j++){
  int4 q=passageBounds(lookup[(d&1023u)+j].x);
  if(p.x<q.x)hi.x=min(hi.x,q.x-1);
  else if(p.x>q.z)lo.x=max(lo.x,q.z+1);
  else if(p.y<q.y)hi.y=min(hi.y,q.y-1);
  else if(p.y>q.w)lo.y=max(lo.y,q.w+1);
  else{lo=max(lo,q.xy);hi=min(hi,q.zw);insideAny=true;}
 }
 if(!insideAny)lo=hi=p;
 return uint(lo.x)|(uint(lo.y)<<7u)|(uint(hi.x)<<14u)|(uint(hi.y)<<21u);
}
void passagePush(uint start,inout uint n,inout int2 prev,int2 p){
 int2 d=p-prev;
 uint pair=(uint(d.x)&255u)|((uint(d.y)&255u)<<8u);
 uint i=start+(n>>1u);
 if(n&1u)cells[i]=(cells[i]&65535u)|(pair<<16u);
 else cells[i]=0x80800000u|pair;
 prev=p;n++;
}
// A straight segment may skip an interior turn only when it intersects
// the shared interval of both boxes. For a room seam this is the exact
// half-cell boundary. Never drop consecutive transitions or the first
// transition (the live player can move inside the cached source area).
uint passagePath(uint lane,uint target,uint start,uint stride){
 uint v=cells[780u+lane];
 if(v==0xffffffffu)return 0u;
 v&=1023u;
 uint n=0u;
 int2 prev=passageOrigin(lookup[v].y&255u);
 int4 firstBox=passageBounds(lookup[v].x)+prev.xyxy;
 int2 hero=unpack(packet[11])-unpack(packet[24]);
 if(!passageInside(firstBox,hero)){
  int2 approach=clamp(hero,firstBox.xy,firstBox.zw);
  passagePush(start,n,prev,approach);
 }
 int2 p=0,q=0,centre2=0,extent=0;
 bool held=false;
 [loop]for(uint k=0u;k<56u;k++){
  uint4 row=lookup[v];
  uint step=(row.z>>(lane*7u))&127u;
  int2 origin=passageOrigin(row.y&255u);
  int4 box=passageBounds(row.x)+origin.xyxy;
  int2 lo=0,hi=0;
  int2 first=unpack(packet[28u+target]),second=first;
  if(step!=66u){
   uint link=0u;
   if(step>=64u){
    if(step>65u)break;
    link=(row.w>>((step-64u)*16u))&65535u;
    if(link>=8192u)break;
    v=link>>3u;
   }else v=(row.y>>8u)+step;
   uint4 dst=lookup[v];
   int2 destOrigin=passageOrigin(dst.y&255u);
   int4 other=passageBounds(dst.x)+destOrigin.xyxy;
   lo=max(box.xy,other.xy);hi=min(box.zw,other.zw);
   if(step>=64u){
    first=origin+passagePort(row.y&255u,link&7u);
    second=destOrigin+passagePort(dst.y&255u,(link&7u)^2u);
   }else first=second=(lo+hi)/2;
  }
  if(step==66u)first=clamp(first,box.xy,box.zw);
  bool skip=false;
  if(held){
   int2 d=first-prev,c=centre2-2*prev;
   skip=n!=0u&&all(abs(d)<=127)&&abs(c.x*d.y-c.y*d.x)<=extent.x*abs(d.y)+extent.y*abs(d.x);
   if(!skip){
    passagePush(start,n,prev,p);
    if(n>=stride*2u)break;
    if(any(q!=p))passagePush(start,n,prev,q);
    if(n>=stride*2u)break;
   }
  }
  if(step==66u||skip){
   passagePush(start,n,prev,first);
   if(step==66u){
    if(any(second!=first)){
     if(n>=stride*2u)break;
     passagePush(start,n,prev,second);
    }
    return 128u|((n+1u)>>1u);
   }
   if(n>=stride*2u)break;
   if(any(second!=first))passagePush(start,n,prev,second);
   if(n>=stride*2u)break;
   held=false;
  }else {
   p=first;q=second;
   centre2=lo+hi;
   extent=max(hi-lo,0);
   held=true;
  }
 }
 return (n+1u)>>1u;
}
