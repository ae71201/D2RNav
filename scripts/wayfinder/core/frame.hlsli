#include "contract.hlsli"

uint proof(uint g,uint a){return 0x85ce1207u^g*0x9e3779b9u^a;}

// The cache and the published result share immutable geometry until a miss.
// Exclude the player and actor signal so a cache hit only writes motion.
uint sceneProof(uint seed,uint level,uint origin,uint extent,uint flags){
 uint h=proof(seed,level)^origin^(extent*0x9e3779b9u)^(flags&0xffffffu);
 UNROLL for(uint i=0;i<WF_CAPACITY+2;i++){
    h=(h^bins[0].words[WF_POINTS+i])*16777619u;
 }
 return h;
}
void publish(uint state){
 DeviceMemoryBarrier();
 bins[0].words[WF_STATUS]=WF_VERSION|state;
}
void clearScene(uint state,uint act){
 bins[0].words[WF_FLAGS]=act;
 bins[0].words[WF_AREA]=0;
 bins[0].words[WF_ORIGIN]=0;
 bins[0].words[WF_SPAN]=0;
 bins[0].words[WF_FILTERED]=0;
 bins[0].words[WF_FRACTION]=0;
 bins[0].words[237]=0;
 // WAIT publishes no geometry. The last confirmed departure is private
 // and must survive a loading gap until the destination can be validated.
 if(state==WF_EMPTY){bins[0].words[238]=0;bins[0].words[230]=0;}
 UNROLL for(uint i=0;i<WF_CAPACITY+2;i++)bins[0].words[WF_POINTS+i]=0;
 publish(state);
}
uint storeTargets(uint level,uint act){
 uint mask=0;
 uint2 ids=0;
 uint2 order=uint2(routeIds[level],tailIds(level));
 UNROLL for(uint slot=0;slot<WF_CAPACITY;slot++){
    uint i=slot&3;
    uint value=slot<4?pins[i]:extraPins[i];
    uint label=order[slot>>2]&(255u<<(i*8));
    bool valid=value!=0&&label!=0;
    bins[0].words[WF_POINTS+slot]=valid?value-1:0;
    if(valid){mask|=1u<<slot;ids[slot>>2]|=label;}
 }
 bins[0].words[WF_IDS]=ids.x;
 bins[0].words[WF_IDS+1]=ids.y;
 return act|(mask<<8)|((approximate&mask)<<16);
}
