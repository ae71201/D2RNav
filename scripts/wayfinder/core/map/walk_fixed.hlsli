// Map walking only. The atlas stores a shared opening on each traversable
// cell boundary. walkVariant retains the template across graph cache hits.
#include "walk_fixed_data.hlsli"

// At the docks two narrow planks extend past a grid seam. Move the
// boundary and its crossing together, so the next step on the deck
// cannot select a cached bend back at the other end of the plank.
int2 walkDockCell(int2 p,int2 cell){
 if(all(uint2(p-int2(142,40))<uint2(7,9))&&(p.x<148||p.y<47))cell.y=1;
 if(all(uint2(p-int2(80,93))<uint2(5,7)))cell.y=5;
 if(all(uint2(p-int2(85,110))<uint2(15,5)))cell.x=3;
 return cell;
}
int2 walkDockDoor(int2 p){
 if(p.x==145&&uint(p.y-39)<2u)return int2(145,49);
 if(p.x==82&&uint(p.y-99)<2u)return int2(82,92);
 if(p.y==112&&uint(p.x-79)<2u)return int2(82,112);
 return p;
}

uint walkFixedChoice(uint level,uint recipe){
 uint n=recipe>>16;
 if(n<=1u)return 0u;
 if(level==1u){
  int2 o,b;uint shape;
  outdoorRect(2u,o,b,shape);
  if(o.x+b.x==orig.x)return 0u;
  if(o.x==orig.x+span.x)return 1u;
  return o.y+b.y==orig.y?2u:3u;
 }
 if(level==27u)return court;
 if(level==40u)return rect(41u).x<orig.x?0u:1u;
 if(level==45u){
  int4 r=rect(44u);
  if(r.x+r.z==orig.x)return 0u;
  if(r.x==orig.x+span.x)return 1u;
  return r.y+r.w==orig.y?2u:3u;
 }
 if(level>=125u){
  uint2 stream=levelRng(level);
  uint2 child=newRoom(stream);
  return (roll(child)>>1u)&1u;
 }
 return roomVariant(level,(recipe>>8)&255u,n);
}

uint walkCrossings(uint i){
 uint word=walkFixedData[(walkVariant&0xffffu)+(i>>1)];
 return (word>>(16u*(i&1u)))&65535u;
}
// Dungeon rows are sorted by cell. A zero result uses its ordinary centre.
// The exceptions retain which side of a wall the player can actually reach.
uint walkDungeonRule(int2 p,uint cellId){
 uint first=walkVariant&65535u;
 uint count=walkFixedData[first]&255u;
 uint base=first+1u+(walkWidth*walkHeight+7u)/8u;
 uint lo=0u,hi=count;
 [loop]while(lo<hi){
  uint mid=(lo+hi)>>1u;
  if((walkFixedData[base+mid]&511u)<cellId)lo=mid+1u;
  else hi=mid;
 }
 uint2 local=uint2(p-walkBase)%10u;
 [loop]for(uint i=lo;i<count;i++){
  uint v=walkFixedData[base+i];
  if((v&511u)!=cellId)break;
  uint2 low=uint2(v>>9u,v>>13u)&15u;
  uint2 high=uint2(v>>17u,v>>21u)&15u;
  if(all(local>=low)&&all(local<=high))return (v>>25u)+1u;
 }
 return 0u;
}
uint walkDungeonHome(int2 p,uint home){
 // Restoring a path has loaded only the layout header, not walkGrid.
 return home|(walkDungeonRule(p,home)<<10u);
}
bool walkFixed(){
 if(area>=137u)return false;
 uint recipe=walkFixedRecipe[area];
 if(!recipe)return false;
 uint k=walkFixedChoice(area,recipe);
 uint first=walkFixedStart[(recipe&255u)+k];
 uint shape=walkFixedData[first];
 uint w=shape&255u,h=(shape>>8)&255u;
 walkBegin(area==91u?5:0,int2((shape>>16)&255u,shape>>24),w,h);
 walkVariant=0x80000000u|(first+1u);
 if(area-90u<2u){
  // The dungeon links are already packed in the solver's four-bit order.
  [loop]for(uint j=0u;j<(w*h+7u)/8u;j+=stepOnce)
   walkGrid[j]=walkFixedData[first+2u+j];
  return true;
 }
 if(area==74u)walkVariant|=roomVariant(74u,1u,4u)<<16u;
 if(area-51u<4u){
  // The four palace rooms have fixed seams but independent interiors.
  // File variants used by the stairs and waypoint have dedicated rows.
  uint2 state=levelRng(area);
  walkVariant|=0x40000000u;
  [loop]for(uint j=0u;j<4u;j+=stepOnce){
   [unroll]for(uint k=0u;k<4u;k++)roll(state);
   uint file=roll(state)&1u;
   if(area==52u&&j==3u)file=0u;
   if(area==54u&&(j&1u))file=1u;
   walkVariant|=file<<(16u+j);
  }
 }
 // West/north read the same stored byte as the matching east/south
 // crossing of the previous cell. No direction can become one-way.
 uint last=0u;
 [loop]for(uint i=0u;i<w*h;i+=stepOnce){
  uint v=walkCrossings(i);
  uint above=i>=w?walkCrossings(max(i,w)-w):0u;
  uint doors=uint((last&255u)!=0u)|(uint((v&255u)!=0u)<<1)
            |(uint((v>>8)!=0u)<<2)|(uint((above>>8)!=0u)<<3);
  walkRow(i,doors);
  last=v; // Last column has no east-facing edge.
 }
 return true;
}
int walkFixedTangent(uint level,int2 from,int2 to,int fallback){
 if(!(walkVariant&0x80000000u))return fallback;
 uint v=walkCrossings(walkIndex(min(from,to)));
 uint t=from.x!=to.x?(v&255u):(v>>8);
 return t?int(t)-1:fallback;
}
// One rotating arm of the Sanctuary uses paired pads. The same 60x60
// room may have up to three platforms; crossing the next door is legal
// only after reaching its platform. Re-evaluate after each transfer.
bool walkFixedTransfer(int2 from,int2 to,out int2 localPad){
 localPad=0;
 uint arm=(walkVariant>>16u)&3u;
 int2 rel=from-7;
 int along=arm==0u?rel.x:arm==2u?-rel.x:arm==1u?-rel.y:rel.y;
 int across=abs((arm&1u)?rel.x:rel.y);
 // The cross-link four cells from the centre is an ordinary bridge.
 if(along<1||along>6||across>1||(along==4&&across==0))return false;
 uint mask=walkLinks(from);
 if(countbits(mask)<2)return false;
 int2 cellStart=60*from,here=person-orig-cellStart;
 if(any(uint2(here)>=60u))return false;
 int2 d=to-from;
 int2 edge=5+d*5+max(d,0);
 uint a=(walkPadSector[mask*12u+uint(here.y/5)]>>(2u*uint(here.x/5)))&3u;
 uint b=(walkPadSector[mask*12u+uint(edge.y)]>>(2u*uint(edge.x)))&3u;
 if(a==b)return false;
 uint pad=(walkPadNext[mask*3u+a]>>(16u*(b-uint(b>a))))&65535u;
 localPad=cellStart+int2(pad&63u,pad>>6u);
 return pad!=0u;
}
