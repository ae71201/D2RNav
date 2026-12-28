// Room interiors are compiled into the walking compute permutation. Nothing
// in this table depends on a game seed, a screen position or a target order.
#include "walk_portal_data.hlsli"
static const uint PORTAL_MAZE=0x504f5254u;
bool portalActive(){
 return walkVariant==PORTAL_MAZE||((walkVariant>>30u)==3u&&packet[23]-51u<4u);
}
uint portalWords(uint size,uint variant){
 return (size+7u)/8u+(variant!=PORTAL_MAZE&&packet[23]-76u<3u?3u:0u)+(variant==PORTAL_MAZE?(size+2u)/3u:0u);
}
uint portalPresetId(uint def,uint file){
 return ((portalPreset[min(def/3u,portalPresetCount-1u)]>>((def%3u)*10u))&1023u)+file;
}
// Keep the original four door bits hot for BFS. Three ten-bit room
// template indices share each word immediately after those door rows.
uint portalSlot(uint v){return (walkWidth*walkHeight+7u)/8u+v/3u;}
void portalWrite(uint v,uint def,uint file){
 walkGrid[portalSlot(v)]|=portalPresetId(def,file)<<((v%3u)*10u);
}
uint portalKind(uint v){
 return (walkGrid[portalSlot(v)]>>((v%3u)*10u))&1023u;
}
