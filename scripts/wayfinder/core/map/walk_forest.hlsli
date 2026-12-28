// A jungle room can contain several disconnected banks. Use the low
// six bits for a local vertex and the next four for the room. A side
// matches only the mirrored opening on the other side of the seam.
uint forestAddress(uint room){
 uint kind=(walkGrid[2u+(room>>2u)]>>(8u*(room&3u)))&255u;
 return forestRoom(kind);
}
// One outward search per bank change serves all six destinations. Each
// vertex has a local tree and at most one matching edge in a neighbouring
// room. The twelve pairs of masks fit in the retired seed workspace.
void forestVertex(uint v){
 if(v>=768u)return;
 uint room=v>>6u,k=v&63u,addr=forestAddress(room);
 uint n=forestNode(addr)>>10u;
 if(k>=n){lookup[v]=0u;return;}
 uint node=forestNode(addr+k);
 lookup[v]=uint4(node|65536u,pack(walkXY(room)*160+forestPoint(node)),0u,0u);
}
void forestLink(uint v){
 if(v>=768u||!lookup[min(v,767u)].x)return;
 uint k=v&63u,owner=forestOwner(k,lookup[v].x&65535u);
 uint peer=(v&~63u)+owner;
 if(k<32u)InterlockedOr(lookup[peer].z,1u<<k);
 else InterlockedOr(lookup[peer].w,1u<<(k-32u));
}
struct BankNode{
 uint2 links;
 uint peer,prior;
 bool repeat;
};
BankNode forestEdges(uint v){
 BankNode r=(BankNode)0;
 r.prior=1024u;
 r.peer=1024u;
 if(v>=768u||!lookup[min(v,767u)].x)return r;
 uint node=lookup[v].x&65535u,owner=forestOwner(v&63u,node);
 r.links=lookup[v].zw;
 if(owner<32u)r.links.x|=1u<<owner;
 else r.links.y|=1u<<(owner-32u);
 uint x=node&31u,y=(node>>5u)&31u;
 uint side=x==0u?1u:x==31u?2u:y==31u?4u:y==0u?8u:0u;
 uint room=v>>6u;
 if(walkBits(room)&side){
  uint next=walkNeighbor(room,side);
  if(next<12u){
   uint opposite=(node&1023u)^(side<4u?31u:992u);
   [loop]for(uint j=0u;j<8u;j++){
    uint other=next*64u+j;
    if((lookup[other].x&66559u)==(65536u|opposite)){
     r.peer=other;
     break;
    }
   }
  }
 }
 if(v==cells[24]){r.prior=v;r.repeat=true;}
 return r;
}
// Read only the previous generation. Repeat each discovery once to bring
// both copies up to date, even across wave and workgroup-size boundaries.
void forestSpread(inout BankNode r,uint v,uint src,uint dst,uint epoch){
 if(v>=768u||(r.prior!=1024u&&!r.repeat))return;
 uint room=v>>6u;
 bool send=r.repeat;
 r.repeat=false;
 if(r.prior==1024u){
  uint2 hit=lookup[src+room].xy&r.links;
  if(hit.x)r.prior=room*64u+uint(firstbitlow(hit.x));
  else if(hit.y)r.prior=room*64u+32u+uint(firstbitlow(hit.y));
  else if(r.peer<768u){
   uint2 remote=lookup[src+(r.peer>>6u)].xy;
   if(((r.peer&32u)?remote.y:remote.x)&(1u<<(r.peer&31u)))r.prior=r.peer;
  }
  if(r.prior<768u){send=true;r.repeat=true;}
 }
 if(send){
  if(v&32u)InterlockedOr(lookup[dst+room].y,1u<<(v&31u));
  else InterlockedOr(lookup[dst+room].x,1u<<(v&31u));
  InterlockedMax(lookup[dst].z,epoch);
 }
}
void forestCollect(uint i,uint mask,BankNode r){
 if(i>=768u||!lookup[min(i,767u)].x)return;
 int2 pos=unpack(lookup[i].y);
 lookup[i].x=r.prior;
 [loop]for(uint s=0u;s<6u;s++){
  if(!(mask&(1u<<s)))continue;
  int2 d=pos-unpack(packet[28u+s]);
  uint score=(uint(dot(d,d))<<10u)|i;
  if((i>>6u)==cells[8u+s])InterlockedMin(cells[s],score);
  if(r.prior!=1024u)InterlockedMin(cells[16u+s],score);
 }
}
void forestBuild(uint lane,uint mask){
 if(lane<24u)lookup[768u+lane]=0u;
 if(lane<6u){
  cells[lane]=cells[16u+lane]=0xffffffffu;
  stepOnce=mapStep;
  cells[8u+lane]=walkNearest(unpack(packet[28u+lane]));
 }
 if(!lane){
  int2 p=unpack(packet[11])-unpack(packet[24]);
  uint room=walkIndex(walkLocalCell(p));
  uint kind=(walkGrid[2u+(room>>2u)]>>(8u*(room&3u)))&255u;
  uint key=forestStartKey(kind,p-walkXY(room)*160);
  cells[24]=key==255u?1024u:room*64u+(key&63u);
  cells[25]=key;
 }
 forestVertex(lane);
 forestVertex(lane+512u);
 GroupMemoryBarrierWithGroupSync();
 forestLink(lane);
 forestLink(lane+512u);
 GroupMemoryBarrierWithGroupSync();
 BankNode a=forestEdges(lane),b=forestEdges(lane+512u);
 // The initial source must be visible in both generations.
 if(a.repeat||b.repeat){
  uint i=cells[24];
  uint k=768u+(i>>6u);
  if(i&32u)lookup[k].y=1u<<(i&31u);
  else lookup[k].x=1u<<(i&31u);
 }
 GroupMemoryBarrierWithGroupSync();
 [loop]for(uint j=0u;j<176u;j++){
  uint src=768u+(j&1u)*12u,dst=780u-(j&1u)*12u;
  if(lookup[src].z!=j)break;
  forestSpread(a,lane,src,dst,j+1u);
  forestSpread(b,lane+512u,src,dst,j+1u);
  GroupMemoryBarrierWithGroupSync();
 }
 forestCollect(lane,mask,a);
 forestCollect(lane+512u,mask,b);
 GroupMemoryBarrierWithGroupSync();
}
// An exit can be on the other side of a level boundary. End at the
// nearest reachable bank and never claim a direct crossing to it.
uint walkForestPath(uint slotIndex,int2 dest,uint start,uint capacity){
 uint source=cells[24],goal=cells[slotIndex]&1023u;
 if(source>=768u||cells[16u+slotIndex]==0xffffffffu)return 0u;
 bool reached=goal<768u&&lookup[min(goal,767u)].x<768u;
 uint current=reached?goal:cells[16u+slotIndex]&1023u;
 uint n=0u,base=32u+slotIndex*90u;
 [loop]while(current!=source&&n<176u){
  uint pos=base+(n>>1u);
  cells[pos]=(n&1u)?cells[pos]|(current<<16u):current;
  current=lookup[current].x;
  n++;
 }
 uint written=0u;
 bool skip=false;
 if((cells[25]&64u)&&n){
  uint room=source>>6u;
  uint parent=forestNode(forestAddress(room)+(source&63u))>>10u;
  uint next=(cells[base+((n-1u)>>1u)]>>(((n-1u)&1u)*16u))&65535u;
  skip=next==(room<<6u)+parent;
 }
 if(!skip)cells[start+written++]=lookup[source].y;
 [loop]while(n&&written<capacity){
  n--;
  uint v=(cells[base+(n>>1u)]>>((n&1u)*16u))&65535u;
  cells[start+written++]=lookup[v].y;
 }
 if(n||!reached)return written;
 if(written&&cells[start+written-1u]==pack(dest))return written|128u;
 if(written==capacity)return written;
 cells[start+written++]=pack(dest);
 return written|128u;
}
