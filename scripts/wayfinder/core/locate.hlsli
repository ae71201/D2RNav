void locateAndPublish(){
 uint g=WF_WORD(217),act=WF_WORD(219);
#ifdef WF_PIXEL_MAP
 bool fresh=(WF_WORD(216)==SEED_KEY&&WF_WORD(218)==~g);
#else
 bool fresh=WF_WORD(216)==SEED_KEY&&WF_WORD(218)==~g;
#endif
#ifndef WF_BIN_PACKET
 if(!fresh){
  // Only restore a consistent seed. A replica cannot prove where the hero
  // landed while bin zero was unavailable.
  bool disagree=false;
  LOOP for(uint i=1;i<4;i++){
   if(used(counts[i])>252)continue;
   uint h=bins[i].words[252],a=bins[i].words[253];
#ifdef WF_PIXEL_MAP
   if((WF_EITHER(a<1,a>5)||(bins[i].words[254]!=~h||bins[i].words[255]!=proof(h,a))))continue;
#else
   if(WF_EITHER(a<1,a>5)||bins[i].words[254]!=~h||bins[i].words[255]!=proof(h,a))continue;
#endif
   if(WF_BOTH(fresh,h!=g))disagree=true;
   g=h;fresh=true;
  }
  fresh=fresh&&!disagree;
  if(fresh){
   WF_WORD(216)=SEED_KEY;WF_WORD(217)=g;WF_WORD(218)=~g;
   WF_WORD(220)=0;WF_WORD(221)=0;act=0;
   WF_WORD(237)=0;WF_WORD(230)=0;
  }
 }
#endif
#ifdef WF_BIN_PACKET
 // A committed seed reuses the fallback slot for its observed town marker.
 if(!fresh)
#endif
 {
#ifdef WF_PIXEL_MAP
  if((WF_EITHER(face<6,!observed)||((fresh&&WF_WORD(221)==stHash))))WF_WORD(224)=0;
#else
  if(WF_EITHER(face<6,!observed)||(fresh&&WF_WORD(221)==stHash))WF_WORD(224)=0;
#endif
  // An unsuccessful fixed retry must return to relative alignment.
  // stage is zero while a multi-frame solve is still using this origin.
  else if(stage)WF_WORD(224)=gridFromTown?0u:(0x427019b0u^face);
 }
 WF_WORD(WF_POSITION)=0;
 if(!fresh){
  WF_WORD(216)=0;WF_WORD(WF_SEED)=0;WF_WORD(218)=0;
  clearScene(WF_EMPTY,0);
  return;
 }
 uint prior=(act>=1&&act<=5&&WF_WORD(220)==proof(g,act))?act:0;
 act=prior;
#ifdef WF_BIN_PACKET
 // sceneCamera already validated this ray before reading any history.
 float2 hero=cameraPlayer(cam[12].xyz,cam[11].xyz);
 bool seen=false;
#else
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
 if(WF_EITHER(any(hero<0),any(hero>65534))){clearScene(WF_SEEDED,act);return;}
#endif
 game=g;person=int2(round(hero));
 WF_WORD(WF_POSITION)=pack(person);
 // Five-bit act masks for town, waypoint, close waypoint, close town,
 // and landmarks. Distant outgoing anchors cannot eclipse a landing.
 uint towns=sceneActs&ACT_BITS,sites=(sceneActs>>SITE_SHIFT)&ACT_BITS,marks=(sceneActs>>FIX_SHIFT)&ACT_BITS;
 if(WF_BOTH(ranked,nowAct==1))towns|=2;
 uint close=((sceneActs>>CLOSE_SITE_SHIFT)|(sceneActs>>CLOSE_TOWN_SHIFT))&ACT_BITS;
 uint candidates=close?close:(sites|marks|towns);
 if(countbits(candidates)>1){clearScene(WF_SEEDED,prior);return;}
 if(candidates)act=firstbitlow(candidates);
 if(!act){clearScene(WF_SEEDED,0);return;}
 uint bit=1u<<act;
 uint lv=WF_WORD(WF_AREA),o=WF_WORD(WF_ORIGIN),z=WF_WORD(WF_SPAN);
 uint flags=WF_WORD(WF_FLAGS)&0xffffffu;
 uint prev=WF_WORD(242),motion=WF_WORD(226);
#ifdef WF_PIXEL_MAP
 bool history=((prior&&g==WF_WORD(238))&&WF_WORD(230)==(proof(g,prior)^prev^motion));
#else
 bool history=prior&&g==WF_WORD(238)&&WF_WORD(230)==(proof(g,prior)^prev^motion);
#endif
 uint last=history?((motion>>8)&255):0;
 uint portal=history&&act==prior?motion>>24:0;
#ifdef WF_PIXEL_MAP
 bool validLast=(WF_BOTH(WF_BOTH(last,lv==last),act==prior)&&((flags&7)==act&&WF_WORD(237)==sceneProof(g,lv,o,z,flags)));
#else
 bool validLast=WF_BOTH(WF_BOTH(last,lv==last),act==prior)&&(flags&7)==act&&WF_WORD(237)==sceneProof(g,lv,o,z,flags);
#endif
 if(WF_BOTH((marks&bit),landmarkIndex!=0xffffffffu)){
  uint k=lightOffset(landmarkIndex&65535);
  uint kind=uint(lights[k+1].w);
  if((kind<317?3:4)==act){
   fixKind=kind;
   landmark=int2(round((worldXZ(lights[k].xyz)-5)*.5));
  }
 }
 if(WF_BOTH((sites&bit),siteIndex!=0xffffffffu)){
   uint k=lightOffset(siteIndex&65535);
   float2 p=stationXZ(lights[k].xyz)*.5;
   if(siteAct(lights[k+1].w,int2(p))==act){
    stationAct=act;stationPos=int2(round(p));
   }
 }
 // Geometry corrections are valid only in their original game.
 uint geom=WF_WORD(232),gh=WF_WORD(234),rh=WF_WORD(235),lastSignal=WF_WORD(243);
 bool geomValid=WF_WORD(233)==(proof(g,0x48443133u)^geom^(gh*0x9e3779b9u)^(rh*16777619u)^lastSignal);
 if(geomValid){
   savedWest=geom&127;savedEast=(geom>>7)&127;
   savedSand=(geom>>14)&511;forestKey=(geom>>23)&63;savedIce=geom>>29;
   gateHint=unpack(gh&0x1fff1fffu);riverHint=unpack(rh);
 }
 // Keep the actual observed station centre for a possible later departure.
 // Landmark hashes use the high bit, outside the supported world bounds.
 uint evidence=pack(stationPos);
 if(fixKind)evidence=0x80000000u|((fixKind*0x45d9f3bu)^(pack(landmark)*16777619u)^evidence);
 // Late waypoint/preset information takes precedence even within a cached
 // rectangle. Losing the marker alone does not invalidate a measured exit.
 bool hit=WF_BOTH(WF_BOTH(validLast,inside(person,unpack(o),unpack(z))),(WF_EITHER(!evidence,(WF_BOTH(geomValid,lastSignal==evidence)))));
 if(WF_WORD(231)==(proof(g,42)^WF_WORD(254)^(WF_WORD(255)*16777619u))){
  desertA=unpack(WF_WORD(254));desertB=unpack(WF_WORD(255));
 }
 int2 travel=abs(person-unpack(prev));
 bool localStep=WF_BOTH(history,all(travel<=96));
 bool nearStation=WF_BOTH(WF_BOTH(WF_BOTH(history,geomValid),lastSignal),WF_BOTH(!(lastSignal&0x80000000u),all(abs(unpack(prev)-unpack(lastSignal))<=12)));
 bool transfer=WF_BOTH(WF_BOTH(history,!localStep),(WF_EITHER(nearStation,townArea(last))));
 // A landing can lie *inside* the old town rectangle. Don't keep drawing
 // that town while the waypoint streams in. Small connected walks still work.
 bool townGap=WF_BOTH(WF_BOTH(!candidates,townArea(last)),any(travel>16));
 if(WF_EITHER(!localStep,townGap))hit=false;
#ifdef WF_WALK
 // Losing the optional path must never discard an otherwise valid
 // departure, measurement or player smoothing history.
 bool rebuild=false;
 [branch]if(hit&&(flags&0xff00u)){
  rebuild=!walkRestore();
  if(rebuild){walkWidth=0u;walkVariant=0u;}
 }
 [branch]if(!hit||rebuild){
#else
 [branch]if(!hit){
#endif
   // First resolve the bounds. In particular, a late station can change
   // the inferred layout before we decide whether this landing is possible.
   findArea(act);
   bool station=WF_BOTH(stationAct,(WF_EITHER(stationArea(area),area==134)));
   bool witnessed=WF_EITHER((WF_BOTH((towns&bit),townArea(area))),(WF_BOTH(fixKind,(act==3?(area>=79&&area<=83):(area>=104&&area<=107)))));
   bool needExit=false;
#ifdef WF_PIXEL_MAP
   bool physicalDoor=(WF_BOTH(last,act==prior)&&connected(last,area));
#endif
   if(WF_BOTH(WF_BOTH(area,!witnessed),WF_BOTH(last,act==prior))){
    bool same=WF_BOTH(last==area,!townGap);
    bool returning=WF_BOTH(townArea(last),portal==area);
#ifdef WF_PIXEL_MAP
    bool door=physicalDoor;
#else
    bool door=connected(last,area);
#endif
    bool home=WF_BOTH(WF_BOTH(!townArea(last),!transfer),townArea(area));
    witnessed=returning||home||(!transfer&&(same||door));
    if(transfer){
     // Loading clears the old exits but keeps the verified departure.
     // Town red portals only need that departure and the resolved bounds.
     // Ordinary doors still require evidence at one end of the crossing.
     if(townRedPortal(last,area))witnessed=true;
     else if(WF_BOTH(door,validLast))witnessed=witnessed||atExit(last,area,flags,unpack(prev)-unpack(o));
     needExit=!witnessed&&(same||(door&&!validLast));
    }
   }
   // The bridge and the monastery adjust their bounds during expansion.
   // Preserve the two-cell edge fallback when no area was found.
   if(WF_BOTH(WF_BOTH(WF_BOTH(area,area!=28),area!=107),WF_BOTH(WF_BOTH(!witnessed,!station),!needExit))){
    clearScene(WF_SEEDED,prior);
    return;
   }
#ifdef WF_BIN_PACKET
   // Gate hints fit in 13 bits per axis. The top three bits exclude difficulty rules.
   allowedRules=geomValid?7u^(gh>>29):7u;
   if(WF_EITHER(!allowedRules,!history))allowedRules=7u;
#ifdef WF_PIXEL_MAP
   landingFrom=physicalDoor&&!townArea(last)?last:0u;
#else
   landingFrom=last&&act==prior&&connected(last,area)&&!townArea(last)?last:0u;
#endif
   leftOtherStair=geomValid&&landingFrom>=21&&landingFrom<=23&&area==landingFrom+1&&
      (allowedRules==5u||allowedRules==6u)&&lastSignal==(0x80000000u|prev);
#endif
   if(area)resolveArea(act);
   if(WF_EITHER(!area,!inside(person,orig,span))){
    // Permit the old edge only after testing the adjacent rectangle.
    if(WF_BOTH(WF_BOTH(WF_BOTH(!candidates,!townGap),validLast),WF_BOTH(localStep,inside(person,unpack(o)-2,unpack(z)+4)))){
     hit=true;
    }else{
     clearScene(WF_SEEDED,prior);
     return;
    }
   }
   if(!hit){
    if(WF_BOTH(!witnessed,!(station&&inside(stationPos,orig-2,span+4)))){
#ifdef WF_PIXEL_MAP
     if((!needExit||!atResolvedExit(last==area?0:last))){
#else
     if(!needExit||!atResolvedExit(last==area?0:last)){
#endif
      clearScene(WF_SEEDED,prior);
      return;
     }
    }
    if(WF_BOTH(WF_BOTH(townArea(area),last),WF_BOTH(!townArea(last),act==prior)))portal=last;
    if(!townArea(area))portal=0;
    lv=area;o=pack(orig);z=pack(span);
    if(WF_BOTH(act==2,desertA.x)){
     WF_WORD(254)=pack(desertA);WF_WORD(255)=pack(desertB);
     WF_WORD(231)=proof(g,42)^pack(desertA)^(pack(desertB)*16777619u);
    }
    geom=savedWest|(savedEast<<7)|(savedSand<<14)|(forestKey<<23)|(savedIce<<29);
    gh=pack(gateHint);rh=pack(riverHint);
#ifdef WF_BIN_PACKET
    gh|=(7u^allowedRules)<<29;
    if(!evidence)evidence=otherTowerStair;
#endif
    WF_WORD(232)=geom;WF_WORD(234)=gh;WF_WORD(235)=rh;WF_WORD(243)=evidence;
    WF_WORD(233)=proof(g,0x48443133u)^geom^(gh*0x9e3779b9u)^(rh*16777619u)^evidence;
    WF_WORD(238)=g;WF_WORD(WF_AREA)=lv;
    WF_WORD(WF_ORIGIN)=o;WF_WORD(WF_SPAN)=z;
    flags=storeTargets(lv,act);
    WF_WORD(237)=sceneProof(g,lv,o,z,flags);
   }
 }
 WF_WORD(219)=act;WF_WORD(220)=proof(g,act);
#ifndef WF_BIN_PACKET
 LOOP for(uint j=1;j<4;j++)if(used(counts[j])<=252){
  bins[j].words[252]=g;bins[j].words[253]=act;bins[j].words[254]=~g;bins[j].words[255]=proof(g,act);
 }
#endif
 // Preserve the optional filtered sample separately from the logical position.
 float2 display=hero;
 if(WF_BOTH(hit,all(travel<=8))){
  float2 last=unpack(prev)+(float2(unpack(motion&0x00ff00ffu))-128.)/32.;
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
 // Each signed residual fits in one byte. Use the two spare bytes for
 // the trusted departure and the same-act town portal return level.
 motion=(pack(int2(round((display-person)*32))+128)&0x00ff00ffu)|(lv<<8)|(portal<<24);
 WF_WORD(226)=motion;
 WF_WORD(230)=proof(g,act)^pack(person)^motion;
 // Byte 0 holds the signed residuals. Byte 1 hides selected HUD slots
 // without removing their coordinates from physical door validation.
 WF_WORD(WF_FILTERED)=pack(whole);
 WF_WORD(WF_FRACTION)=fracCode|(hiddenTargets(lv)<<8);
 WF_WORD(WF_FLAGS)=flags|(uint(seen)<<24);
 WF_WORD(242)=pack(person);
#ifdef NAV_EDGE_CACHE
 if(flags&0xff00u){ DeviceMemoryBarrier(); muLayout(); }
#endif
 publish((flags&0xff00u)?WF_GUIDING:WF_LOCATED);
}

#undef WF_BOTH
#undef WF_EITHER
