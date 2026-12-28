// inspectStops evaluates several non-mutating prefixes. Only copy a prefix
// when it actually becomes the preferred layout. Extra leaves can shift low.
static uint3 walkLeaves;
static int2 walkLow;
#include "walk_portals.hlsli"
#include "walk_presets.hlsli"
void walkMaze(int2 low,int2 pitch,uint3 leaves){
 int2 high=highRoom;
 [unroll]for(uint j=0;j<3u;j++){
  uint leaf=leaves[j];
  if(leaf)high=max(high,cell((leaf>>2)-1u)+stepDir(leaf&3u));
 }
 int2 extent=high-low+1;
 walkBegin(0,pitch,extent.x,extent.y);
 [loop]for(uint i=0u;i<nroom;i+=stepOnce)walkCell(cell(i)-low,WORK_AT(64+i).x);
 [unroll]for(uint k=0;k<3u;k++){
  uint code=leaves[k];
  if(code){
   uint d=code&3u;
   int2 p=cell((code>>2)-1u)-low;
   walkCell(p,walkLinks(p)|maskFor(d));
   walkCell(p+stepDir(d),maskFor(d^2u));
  }
 }
}
void walkInteriors(int2 low,uint3 leaves,uint3 proposal,bool adaptive){
 uint size=walkWidth*walkHeight;
 uint words=portalWords(size,PORTAL_MAZE);
 walkVariant=0u;
 if(!size||words>96u||nroom>48u)return;
 [loop]for(uint i=(size+7u)/8u;i<words;i+=stepOnce)walkGrid[i]=0u;
 choosePortals(low,leaves,proposal,adaptive);
 walkVariant=PORTAL_MAZE;
}
