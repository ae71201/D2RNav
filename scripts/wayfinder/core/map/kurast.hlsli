// Lower Kurast, Bazaar and Upper Kurast use the same waypoint preset.
// The shuffle is local to the level. Never advance the forest RNG here.
static uint templeLevel;
static uint2 temples;
int2 kurastPreset(uint levelId,bool emitPins){
 if(WF_BOTH(emitPins,templeLevel==levelId)){
  UNROLL for(uint i=0;i<2;i++)if(temples[i])mark(94+(levelId-80)*2+i,unpack(temples[i]-1));
  return 0;
 }
 templeLevel=levelId;temples=0;
 W=10;H=8;regionFlags=0;
 fieldRng=levelRng(levelId);
 skipRng(10);
#ifndef WF_PIXEL_MAP
 LOOP for(uint k=0;k<80;k+=stepOnce)WORK_AT(k).x=(k%10==0||k%10==9||k<10||k>=70)?512:0;
#endif
 bool bazaar=levelId==80;
#ifdef WF_PIXEL_MAP
 uint lo=levelId==79?0u:bazaar?0x00240000u:0x24000018u,hi=0u;
#else
 if(levelId!=79){
  obstacle(3,bazaar?3:4,1,1);obstacle(6,bazaar?3:4,1,1);
  if(!bazaar)obstacle(4,1,2,1);
 }
#endif
 // Temples occupy 2x2; the last optional pass places the waypoint.
 LOOP for(uint j=levelId==79?2:0;j<(emitPins?2:3);j+=stepOnce){
#ifdef WF_PIXEL_MAP
  shuffleFixed(48);
#else
  shuffleRooms(48);
#endif
  LOOP for(uint k=0;k<48;k+=stepOnce){
   uint p=WORK_AT(121+k).x;int x=1+(p&7),y=1+(p>>3);
#ifdef WF_PIXEL_MAP
   uint bit=p&31u;
   if(j==2){
    if(((p<32u?lo:hi)>>bit)&1u)continue;
    return int2(x,y)*40+14;
   }
   if(WF_EITHER(x>=8,y>=6))continue;
   uint left=0x303u<<bit;
   uint lower=p<32u?left:0u;
   uint upper=p>=32u?left:p>=24u?3u<<(p-24u):0u;
   if(((lo&lower)|(hi&upper))!=0u)continue;
   lo|=lower;hi|=upper;
#else
   if(!isFree(x,y))continue;
   if(j==2)return int2(x,y)*40+14;
   if(!isFree(x+1,y)||!isFree(x,y+1)||!isFree(x+1,y+1))continue;
   obstacle(x,y,2,2);
#endif
   int2 u=int2(40*x+(bazaar&&!j?30:20),40*y+(bazaar?(j?35:20):(j?30:20)));
   if(j)temples.y=pack(u)+1;else temples.x=pack(u)+1;
   if(emitPins)mark((bazaar?94:96)+j,u);
   break;
  }
 }
 return 0;
}
// Slums16x16_1 has two PlaceUniqueChest objects at (12,57),(27,52)
// and one at (60,12). Keep the two houses together in placement order.
// Start immediately after the waypoint shuffle, even on a beacon hit.
void lowerKurastChests(int2 wp){
 uint occupied=uint((wp.y/40-1)*8+wp.x/40-1);
 uint lo=occupied<32u?1u<<(occupied&31u):0u;
 uint hi=occupied>=32u?1u<<(occupied&31u):0u;
#ifdef WF_PIXEL_MAP
 shuffleFixed(80);
#else
 shuffleRooms(80);
#endif
 uint placed=0u,file=0u;
 LOOP for(uint k=0u;k<80u;k+=stepOnce){
  // The single-choice Def roll still advances the generator before
  // the first successful placement initializes the file rotation.
  if(!placed)advanceRng();
  uint q=WORK_AT(121u+k).x,x=q%10u,y=q/10u;
  if(WF_EITHER(x-1u>=7u,y-1u>=5u))continue;
  uint p=(y-1u)*8u+x-1u;
  uint bits=0x303u<<(p&31u);
  uint a=p<32u?bits:0u,b=p>=32u?bits:p>=24u?3u<<(p-24u):0u;
  if((lo&a)|(hi&b))continue;
  lo|=a;hi|=b;
  if(!placed)file=advanceRng()%3u;
  file=(file+1u)%3u;
  if(file==1u){
   int2 base=int2(x,y)*40;
   mark(148,base+int2(19,55));
   mark(149,base+int2(60,12));
  }
  if(++placed==4u)break;
 }
}
bool cityInAtlas(int2 xy){
 LOOP for(uint j=0;j<NCITIES;j+=stepOnce)if(all(fromAtlas(fetch_cities(j))==xy))return true;
 return false;
}
// Always switch all three jungle rectangles together. Keeping just a shifted
// Flayer rectangle would leave its cells and upstream gates in the old layout.
void applyForest(uint key){
 treeLayout(key);
 forestKey=key+1;
 kurastBase=rect(79).xy;
}
void alignCity(int2 city){
 if(all(city==rect(79).xy)){kurastBase=city;return;}
 int shortest=100000;uint pick=50;
 LOOP for(uint j=0;j<50;j+=stepOnce){
  uint v=fetch_trees(j);if(!v)continue;
  int2 b=fromAtlas(v),c=fromAtlas(v>>16);
  int2 flayer=b.y<c.y?b:c;
  if(any(flayer!=city+int2(40,320)))continue;
  int2 d=abs((b.y<c.y?c:b)-rect(77).xy);
  int score=d.x+d.y;
  if(score<shortest){shortest=score;pick=j;}
 }
 if(pick<50)applyForest(pick);
}
int2 chooseCity(){
 int2 city=rect(79).xy;
 if(WF_BOTH(fixKind>=310,fixKind<=316)){
  int2 offset=fixKind==310?int2(160,280):fixKind==311?int2(120,-200):fixKind==312?int2(240,-200):
              fixKind==313?int2(120,-480):fixKind==314?int2(240,-480):fixKind==315?int2(80,-720):int2(40,-880);
  int2 b=snapBase(landmark-offset,int2(4960,3080),320);
#ifdef WF_PIXEL_MAP
  if((all(abs(landmark-offset-b)<=14)&&cityInAtlas(b))){return b;}
#else
  if(all(abs(landmark-offset-b)<=14)&&cityInAtlas(b)){return b;}
#endif
 }
 bool station=WF_BOTH(stationAct==3,all(abs(stationPos-person)<=160));
 int2 q=station?stationPos:person;
 if(WF_EITHER(WF_EITHER(q.y>=5000,q.x<4320),q.x>=6000))return 0;
#ifdef WF_PIXEL_MAP
 bool jungleHere=((fits(q,rect(76))||fits(q,rect(77)))||fits(q,rect(78)));
#else
 bool jungleHere=fits(q,rect(76))||fits(q,rect(77))||fits(q,rect(78));
#endif
 bool cityHere=inside(q,city-int2(0,1040),int2(400,1360));
 // An unmarked player in a known area is never a reason to change its map.
 if(WF_BOTH(!station,(WF_EITHER(cityHere,jungleHere))))return 0;
 int2 rel=q-int2(99,-856),trav=snapBase(rel,int2(4960,3080),320);
#ifdef WF_PIXEL_MAP
 bool travMatch=((all(abs(rel-trav)<=6)&&cityInAtlas(trav))&&inside(person,trav+int2(40,-1040),int2(320,320)));
#else
 bool travMatch=all(abs(rel-trav)<=6)&&cityInAtlas(trav)&&inside(person,trav+int2(40,-1040),int2(320,320));
#endif
 // A shifted city beacon can resemble Travincal in another layout.
 // An exact match to this layout wins before considering alternate rows.
 if(WF_BOTH(travMatch,all(trav==city))){return trav;}
 int2 wp=snapBase(q,int2(14,14),40);
 // A marsh fix can leave several plausible Flayer origins. A later, tight
 // city-grid observation can disambiguate them even inside the cached forest.
 bool refineForest=WF_BOTH(WF_BOTH(forestKey,station),all(abs(wp-q)<=3));
 // Some sewer/temple doors are six subtiles off the (14,14) waypoint
 // lattice. Never displace a valid city on that loose a match.
 if(WF_BOTH(WF_BOTH(q.y<3720,all(abs(wp-q)<=(cityHere?3:6))),(WF_EITHER(!jungleHere,refineForest)))){
  // Match only the interior 8x6 lattice and require the player in the same
  // rectangle. Reconstruct each local station once, even for overlapping rows.
  // Prefer the expected level. An exact match in the current layout
  // has score zero; reuse the temple locations from this shuffle.
  int best=100000;int2 chosenCity=0;
  uint preferred=79+uint(max(0,city.y+319-wp.y))/320;
  bool tryFirst=false; if(WF_BOTH(WF_BOTH(cityHere,wp.y>=city.y-640),preferred<=81))tryFirst=fits(person,rect(preferred));
  LOOP for(int j=tryFirst?-1:0;j<3;j+=int(stepOnce)){
   uint id=j<0?preferred:79+j;
   int2 local=kurastPreset(id,false);
   if(j<0){
    if(all(wp==rect(id).xy+local)){kurastBase=city;return 0;}
    continue;
   }
   LOOP for(uint k=0;k<NCITIES;k+=stepOnce){
    int2 base=fromAtlas(fetch_cities(k)),origin=base-int2(0,320*j);
    int2 d=wp-origin;
    if(WF_EITHER(WF_EITHER(any(d<54),any(d>int2(334,254))),!inside(person,origin,int2(400,320))))continue;
    bool exact=all(d==local);
    if(WF_BOTH(!exact,!station))continue;
    int2 dist=abs(base-city);
    int score=(exact?0:8192)+dist.x+dist.y;
    if(score<best){best=score;chosenCity=base;}
   }
  }
  if(WF_BOTH(chosenCity.x,(WF_EITHER(best<8192,!travMatch)))){return chosenCity;}
 }
 if(travMatch){return trav;}
 if(WF_EITHER(WF_EITHER(!station,cityHere),jungleHere))return 0;
 uint pick=50;int score=100000;
 LOOP for(uint j=0;j<50;j+=stepOnce){
  uint v=fetch_trees(j);if(!v)continue;
  int2 b=fromAtlas(v),c=fromAtlas(v>>16);
  int2 swamp=b.y<c.y?c:b,flayer=b.y<c.y?b:c;
  bool marsh=inside(q,swamp,int2(320,960));
  if(WF_BOTH(!marsh,!inside(q,flayer,int2(320,960))))continue;
  int2 origin=marsh?swamp:flayer;
  if(!inside(person,origin,int2(320,960)))continue;
  int2 d=abs(q-origin-int2(160,480));
  int2 drift=abs(flayer-int2(40,320)-city);
  int s=d.x+d.y+(marsh?0:320)+(drift.x+drift.y)/4;
  if(s<score){score=s;pick=j;}
 }
 if(pick<50)applyForest(pick);
 return 0;
}
void calibrateKurast(){
 int2 chosen=chooseCity();
 if(chosen.x)alignCity(chosen);
}
