// Room graph used only by the Map walking permutation. The map owner is
// lane zero. Cells have the native west/east/south/north door bits 1/2/4/8.
groupshared uint walkGrid[96];
groupshared uint walkWidth,walkHeight,walkVariant,walkReady;
groupshared int2 walkBase,walkPitch;
uint walkIndex(int2 p){return uint(p.y)*walkWidth+uint(p.x);}
int2 walkXY(uint i){return int2(i%walkWidth,i/walkWidth);}
bool walkInside(int2 p){return all(uint2(p)<uint2(walkWidth,walkHeight));}
void walkBegin(int2 base,int2 pitch,uint w,uint h){
 walkWidth=0;
 if(!w||!h||w>255||h>255||w*h>768||any(pitch<=0))return;
 walkBase=base;walkPitch=pitch;walkWidth=w;walkHeight=h;
 [loop]for(uint i=0;i<(w*h+7u)/8u;i+=stepOnce)walkGrid[i]=0u;
}
void walkRow(uint i,uint mask){
 if(i>=walkWidth*walkHeight)return;
 uint k=(i&7u)*4u;
 walkGrid[i>>3]=(walkGrid[i>>3]&~(15u<<k))|((mask&15u)<<k);
}
void walkCell(int2 p,uint mask){if(walkInside(p))walkRow(walkIndex(p),mask);}
uint walkBits(uint i){return (walkGrid[i>>3]>>((i&7u)*4u))&15u;}
uint walkLinks(int2 p){if(!walkInside(p))return 0;return walkBits(walkIndex(p));}
