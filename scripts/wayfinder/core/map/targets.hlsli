// Logical target order. Keep the first four slots stable even when an
// optional target is absent. Repeated IDs denote distinct entrances.
static const uint routeIds[137]={
 0x00000000u,0x00000002u,0x00030108u,0x11040209u,0x00038c0au,0x0000060au,0x07050b14u,0x001a060cu,
 0x00000002u,0x00000d03u,0x00050e04u,0x00000f06u,0x00001007u,0x00000009u,0x0000000au,0x0000000bu,
 0x0000000cu,0x038d1312u,0x00000011u,0x00000011u,0x00000615u,0x00001614u,0x00001715u,0x00001816u,
 0x00001917u,0x00008e18u,0x00001b07u,0x00001c1au,0x00001b1du,0x00001e1cu,0x00001f1du,0x0000201eu,
 0x0000211fu,0x00002220u,0x00002321u,0x00002422u,0x00002523u,0x00008f24u,0x00000090u,0x00000091u,
 0x322f2f29u,0x00372a28u,0x00382b29u,0x003e2c2au,0x00412d2bu,0x00003a2cu,0x000000a2u,0x00282830u,
 0x0000312fu,0x0000309du,0x00333328u,0x34343232u,0x35353333u,0x36363434u,0x004a3535u,0x0000293bu,
 0x00002a39u,0x0000383cu,0x00002d3du,0x00003700u,0x0000399eu,0x0000963au,0x00002b3fu,0x00003e40u,
 0x0000a03fu,0x0000002cu,0x009f2e9cu,0x009f2e9cu,0x009f2e9cu,0x009f2e9cu,0x009c2e9fu,0x009f2e9cu,
 0x009f2e9cu,0x00000000u,0x0000369au,0x0000004cu,0x4d4b5455u,0x00004e4cu,0x4c4f5658u,0x0000504eu,
 0x5c515f5eu,0x5c526160u,0x63625351u,0x00a46452u,0x0000004cu,0x0000a54cu,0x00004e57u,0x0000565au,
 0x00004e59u,0x0000585bu,0x00000057u,0x00009759u,0x5051515du,0x0000985cu,0x00000050u,0x00000050u,
 0x00000051u,0x00000051u,0x00000052u,0x00000052u,0x00006553u,0x00006466u,0x0067a665u,0x00000068u,
 0x00006967u,0x00006a68u,0x00006b69u,0x006aa16cu,0x00000000u,0x0000006eu,0x00006f6du,0x0000706eu,
 0x0000716fu,0x00707372u,0x00009971u,0x00717475u,0x00000073u,0x00007673u,0x00757877u,0x00000076u,
 0x00008076u,0x0000007au,0x00007b79u,0x00007c7au,0x00007b9bu,0x0000009cu,0x0000009cu,0x0000009cu,
 0x00007881u,0x00008082u,0x00008183u,0x00000000u,0x00000000u,0x00000000u,0x00000000u,0x00000000u,
 0x00000000u
};
uint firstRoutes(uint id){return routeIds[id];}
// All seven doors are traversable even though only the true tomb is drawn.
int2 tombDoor(uint id){
 return id==66?int2(35,35):id==67?int2(29,126):id==68?int2(30,206):id==69?int2(24,285):id==70?int2(133,32):id==71?int2(214,25):int2(295,32);
}
uint tailIds(uint id){
 if(id==76)return 78;
 if(id==78)return 77;
 if(id==80||id==81)return 92|((id-1)<<8);
 return id==92?80:0;
}

// Only the publisher is active here. The solver no longer needs cells.
// Each maze room contributes at most one target (60 rooms plus a gate).
static uint pending;
void assignTarget(uint id,int2 p,bool estimated){
 uint i=pending++*3;
 cells[i]=id|(uint(estimated)<<16);
 cells[i+1]=asuint(p.x);
 cells[i+2]=asuint(p.y);
}
bool gatePosition(uint id,out int2 p);
void resolveTargets(){
 uint first=routeIds[area],more=tailIds(area);
 LOOP for(uint n=0;n<pending;n+=stepOnce){
   uint entry=cells[n*3];
   int2 p=asint(uint2(cells[n*3+1],cells[n*3+2]));
   uint id=entry&65535;
   bool estimated=(entry&65536)!=0;
   if(entry&131072){
    if(!gatePosition(id,p))continue;
    estimated=area<103||area>106;
   }
   if(!id||any(p<0)||any(p>span))continue;
   LOOP for(uint s=0;s<(more?6:4);s+=stepOnce){
    uint i=s&3;
    if((((s<4?first:more)>>(8*i))&255)!=id)continue;
    if((s<4?pins[i]:extraPins[i])!=0)continue;
    if(s<4)pins[i]=pack(p)+1;else extraPins[i]=pack(p)+1;
    if(estimated)approximate|=1u<<s;
    break;
   }
 }
}
void pin(uint name,int x,int y){assignTarget(name,int2(x,y),false);}
void mark(uint name,int2 p){assignTarget(name,p,false);}
