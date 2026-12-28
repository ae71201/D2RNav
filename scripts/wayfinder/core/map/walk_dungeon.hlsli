// Levels 90 and 91. Bends are corridor centres checked against the static
// floor. An iron grille has no edge, even if the adjacent cells both exist.
int2 walkDungeonCentre(uint cellId,uint info){
 int2 p=walkBase+10*walkXY(cellId);
 if(((info>>8u)&511u)==cellId+1u)return p+int2((info>>17u)&15u,(info>>21u)&15u);
 return p+5;
}
uint walkDungeonJoin(int2 p,uint fallback,uint info,out int2 via){
 via=-1;
 int2 pos=walkLocalCell(p);
 uint cellId=walkIndex(pos);
 uint rule=walkDungeonRule(p,cellId);
 if(!rule)return walkBits(cellId)?cellId:fallback;
 uint code=rule-1u;
 if(code<25u)return walkIndex(pos+int2(code%5u,code/5u)-2);
 uint base=(walkVariant&65535u)+1u+(walkWidth*walkHeight+7u)/8u+(info&255u);
 uint v=walkFixedData[base+code-25u];
 via=int2((v>>9u)&255u,(v>>17u)&255u);
 return v&511u;
}
bool walkDungeonAppend(uint start,uint capacity,inout uint n,int2 p){
 if(n){
  int2 b=unpack(cells[start+n-1u]);
  if(all(p==b))return true;
  if(n>=2u){
   int2 a=unpack(cells[start+n-2u]);
   // Keep the first point for live motion within the cached approach.
   // Long straight runs still need to fit a signed byte per axis.
   if(all(abs(p-a)<=127)&&((a.x==b.x&&b.x==p.x)||(a.y==b.y&&b.y==p.y)))n--;
  }
 }
 if(n==capacity)return false;
 cells[start+n++]=pack(p);
 return true;
}
uint walkDungeonPath(uint block,uint root,int2 dest,uint start,uint capacity){
 uint info=walkFixedData[walkVariant&65535u];
 int2 lead,tail;
 uint at=walkDungeonJoin(person-orig,root,info,lead);
 uint goal=walkDungeonJoin(dest,walkNearest(dest),info,tail);
 if(!walkPropagate(block,goal,at))return 0u;
 uint n=0u;
 if(lead.x>=0)walkDungeonAppend(start,capacity,n,lead);
 [loop]for(uint k=0u;k<walkWidth*walkHeight;k+=stepOnce){
  if(!walkDungeonAppend(start,capacity,n,walkDungeonCentre(at,info)))return n;
  if(at==goal){
   if(tail.x>=0&&!walkDungeonAppend(start,capacity,n,tail))return n;
   if(!walkDungeonAppend(start,capacity,n,dest))return n;
   return n|128u;
  }
  at=walkNeighbor(at,walkDirection(block,at));
 }
 return n;
}
