#ifdef NAV_DIRECT
// Calibrated for the default camera, 441.94 world units above the player.
float2 cameraPlayer(float3 eye,float3 back) {
    return (eye.xz-back.xz*(441.94/back.y))*.5-.5;
}
#endif
void locateAndPublish(){
 uint g=bins[0].words[217],act=bins[0].words[219];
 bool fresh=bins[0].words[216]==SEED_KEY&&bins[0].words[218]==~g;
 if(!fresh){
  // These adjacent entries belong to the same 8x4 lighting group.
  LOOP for(uint i=1;i<4;i++){
   if(used(counts[i])>252)continue;
   uint h=bins[i].words[252],a=bins[i].words[253];
   if(a<1||a>5||bins[i].words[254]!=~h||bins[i].words[255]!=proof(h,a))continue;
   act=a;g=h;fresh=true;
   bins[0].words[216]=SEED_KEY;bins[0].words[217]=g;bins[0].words[218]=~g;
   bins[0].words[220]=proof(g,act);bins[0].words[221]=0;
   break;
  }
 }
 if(face<6||!observed||(fresh&&bins[0].words[221]==stHash))bins[0].words[224]=0;
 else if(stage&&face>=6&&observed>=12)bins[0].words[224]=0x427019b0u^face;
 bins[0].words[WF_POSITION]=0;
 if(!fresh){
  bins[0].words[216]=0;bins[0].words[WF_SEED]=0;bins[0].words[218]=0;
  clearScene(WF_EMPTY,0);
  return;
 }
 uint prior=(act>=1&&act<=5&&bins[0].words[220]==proof(g,act))?act:0;
 act=nowAct?nowAct:prior;
 float3 eye=cam[12].xyz,back=cam[11].xyz;
#ifdef NAV_DIRECT
 if(abs(back.y)<.025){clearScene(WF_SEEDED,act);return;}
 float2 hero=cameraPlayer(eye,back);
 bool seen=false;
#else
 float2 hero=eye.xz;
 if(abs(back.y)>.025)hero-=back.xz*(eye.y/back.y);
 bool seen=actorIndex!=0xffffffffu;
 if(seen)hero=worldXZ(lights[lightOffset(actorIndex&65535)].xyz);
 hero*=.5;
#endif
 if(any(hero<0)||any(hero>65534)){clearScene(WF_SEEDED,act);return;}
 game=g;person=int2(round(hero));
 bins[0].words[WF_POSITION]=pack(person);
 uint lv=bins[0].words[WF_AREA],o=bins[0].words[WF_ORIGIN],z=bins[0].words[WF_SPAN];
 uint flags=bins[0].words[WF_FLAGS]&0xffffffu;
 bool validLast=lv>0&&lv<=136&&g==bins[0].words[238]&&(flags&7)==act&&
      bins[0].words[237]==sceneProof(g,lv,o,z,flags);
 uint prev=bins[0].words[242];
 if(landmarkIndex!=0xffffffffu){
  uint k=lightOffset(landmarkIndex&65535);
  fixKind=uint(lights[k+1].w);
  landmark=int2(round((worldXZ(lights[k].xyz)-5)*.5));
 }
 if(actIndex!=0xffffffffu&&(actIndex&0x80000000u)){
   stationAct=nowAct;
   stationPos=int2(round(worldXZ(lights[lightOffset(actIndex&65535)].xyz)*.5));
 }
 // Geometry corrections are valid only in their original game.
 uint geom=bins[0].words[232],gh=bins[0].words[234],rh=bins[0].words[235],lastSignal=bins[0].words[243];
 bool geomValid=bins[0].words[233]==(proof(g,0x48443133u)^geom^(gh*0x9e3779b9u)^(rh*16777619u)^lastSignal);
 if(geomValid){
   savedWest=geom&127;savedEast=(geom>>7)&127;
   savedSand=(geom>>14)&511;forestKey=(geom>>23)&63;savedIce=geom>>29;
   gateHint=unpack(gh);riverHint=unpack(rh);
 }
 uint evidence=(fixKind*0x45d9f3bu)^(pack(landmark)*16777619u)^(stationAct*0x27d4eb2du)^pack(stationPos);
 // Late waypoint/preset information takes precedence even within a cached
 // rectangle. Losing the marker alone does not invalidate a measured exit.
 bool hit=validLast&&inside(person,unpack(o),unpack(z))&&(!evidence||(geomValid&&lastSignal==evidence));
 if(bins[0].words[231]==(proof(g,42)^bins[0].words[254]^(bins[0].words[255]*16777619u))){
  desertA=unpack(bins[0].words[254]);desertB=unpack(bins[0].words[255]);
 }
 int2 travel=abs(person-unpack(prev));
 bool continuous=prior&&g==bins[0].words[238]&&all(travel<=8);
 bool townJump=!nowAct&&validLast&&(lv==1||lv==40||lv==75||lv==103||lv==109)&&any(travel>16);
 if(townJump)hit=false;
#ifdef NAV_DIRECT
 // The broad River of Flame cache also spans the Act II sewer.
 if(lv==107&&!nowAct&&any(travel>96)&&all(abs(unpack(prev)-int2(7800,5919))<=12)
    && inside(person,int2(7500,6500),int2(400,400)))hit=false;
#endif
 [branch]if(!hit){
   if(nowAct){
    bins[0].words[219]=nowAct;bins[0].words[220]=proof(g,nowAct);
    if(prior!=nowAct)bins[0].words[237]=0;

   }
   bool localStep=!townJump&&prior&&g==bins[0].words[238]&&all(travel<=96);
   act=chooseAct(nowAct,prior,localStep,validLast?lv:0);
   if(!act){clearScene(WF_SEEDED,0);return;}
   pins=0;extraPins=0;area=0;approximate=0;
   if(act==1){identify();if((area>=2&&area<=7)||area==39)wild();}
   else otherActs(act);
   if(!area||!inside(person,orig,span)){
    // Preserve the previous scene for a two-subtile rounding gap only
    // after testing the actual adjacent rectangle.
    if(!nowAct&&validLast&&localStep&&act==prior&&inside(person,unpack(o)-2,unpack(z)+4)){
      hit=true;
    }else{
      if(nowAct)bins[0].words[242]=pack(person);
      clearScene(WF_SEEDED,act);
      return;
    }
   }
   if(!hit){
    lv=area;o=pack(orig);z=pack(span);
    if(act==2&&desertA.x){
     bins[0].words[254]=pack(desertA);bins[0].words[255]=pack(desertB);
     bins[0].words[231]=proof(g,42)^pack(desertA)^(pack(desertB)*16777619u);
    }
    geom=savedWest|(savedEast<<7)|(savedSand<<14)|(forestKey<<23)|(savedIce<<29);
    gh=pack(gateHint);rh=pack(riverHint);
    bins[0].words[232]=geom;bins[0].words[234]=gh;bins[0].words[235]=rh;bins[0].words[243]=evidence;
    bins[0].words[233]=proof(g,0x48443133u)^geom^(gh*0x9e3779b9u)^(rh*16777619u)^evidence;
    bins[0].words[238]=g;bins[0].words[WF_AREA]=lv;
    bins[0].words[WF_ORIGIN]=o;bins[0].words[WF_SPAN]=z;
    flags=storeTargets(lv,act);
    bins[0].words[237]=sceneProof(g,lv,o,z,flags);
   }
 }
 bins[0].words[219]=act;bins[0].words[220]=proof(g,act);
 LOOP for(uint j=1;j<4;j++)if(used(counts[j])<=252){
  bins[j].words[252]=g;bins[j].words[253]=act;bins[j].words[254]=~g;bins[j].words[255]=proof(g,act);
 }
 // Preserve the optional filtered sample separately from the logical position.
 float2 display=hero;
 if(hit&&continuous&&bins[0].words[230]==(proof(g,lv)^prev^bins[0].words[226])){
  float2 last=unpack(prev)+(float2(unpack(bins[0].words[226]))-128.)/32.;
  float2 diff=display-last;
  if(dot(diff,diff)<6.25){
   float length2=dot(diff,diff);
   display=length2<.0025?last:last+diff*(length2<.25?.38:.67);
  }
 }
 // Quantize the visual position separately; an extra signed nibble per axis.
 int2 fine=int2(round(display*16));
 int2 whole=(fine+8)>>4;
 uint fracCode=uint(fine.x&15)|(uint(fine.y&15)<<4);
 bins[0].words[226]=pack(int2(round((display-person)*32))+128);
 bins[0].words[230]=proof(g,lv)^pack(person)^bins[0].words[226];
 bins[0].words[WF_FILTERED]=pack(whole);bins[0].words[WF_FRACTION]=fracCode;
 bins[0].words[WF_FLAGS]=flags|(uint(seen)<<24);
 bins[0].words[242]=pack(person);
#ifdef NAV_EDGE_CACHE
 if(flags&0xff00u){ DeviceMemoryBarrier(); muLayout(); }
#endif
 publish((flags&0xff00u)?WF_GUIDING:WF_LOCATED);
}
