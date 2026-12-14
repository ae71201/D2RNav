// Town presets and outdoor fields share world coordinates between acts.
// Probe only on a cache miss. Prefer an actual landing signal over past state.
bool stationArea(uint id){
 uint u=id>>5;
 uint bits=u==0?0x2800007au:u==1?0x2115d09u:u==2?0xbfc00u:u==3?0x86baca0u:2u;
 return (bits&(1u<<(id&31)))!=0;
}
#include "sites.hlsli"
uint chooseAct(uint signal,uint prior,bool continuous,uint last){
 if(signal>=1&&signal<=5)return signal;
 // No rectangle in another act can overrule a local walk, teleport or
 // doorway while its scene lights stream out. Unique remote waypoints can.
 if(continuous&&prior)return prior;
 if(all(abs(person-int2(7800,5919))<=6))return 4;
 bool leftTown=last==1||last==40||last==75||last==103||last==109;
 if(!leftTown&&prior==4&&inside(person,int2(4680,4120),int2(1600,1880)))return 4;
 probing=true;
#ifdef NAV_DIRECT
 uint remote=0;
#endif
 uint possible=0,stations=0,fields=0,atSite=0;
 LOOP for(uint a=1;a<=5;a++){
  area=0;orig=0;span=0;
  if(a==1)locateFirst();else locateOther(a);
  if(area){
   possible|=1u<<a;
#ifdef NAV_DIRECT
   // Only remote, non-calibrating waypoints. Never override a live signal.
   if(area==29||area==35||area==48||area==101||area==113||area==115||area==118||area==129||
      (area==46&&all(abs(person-int2(12678,5178))<=9))||
      (area==52&&all(abs(person-int2(10104,6698))<=9))||
      (area==74&&all(abs(person-int2(25449,5449))<=9)))remote|=1u<<a;
#endif
   [branch]if(leftTown&&matchesSite(area))atSite|=1u<<a;
   if(stationArea(area))stations|=1u<<a;
   if((area>=41&&area<=45)||(area>=76&&area<=83)||(area>=104&&area<=106)||(area>=110&&area<=112)||area==117)
     fields|=1u<<a;
  }
 }
 probing=false;area=0;board=0;boss=0;staff=0;orig=0;span=0;

 // Only infer a different act on a discontinuous jump and strong evidence.
 if(countbits(atSite)==1)return firstbitlow(atSite);
 if(countbits(possible)==1)return firstbitlow(possible);
#ifdef NAV_DIRECT
 if((leftTown||stationArea(last))&&countbits(remote)==1)return firstbitlow(remote);
#endif
 if(prior&&(possible&(1u<<prior)))return prior;
 if(countbits(stations)==1)return firstbitlow(stations);
 if(countbits(fields)==1)return firstbitlow(fields);
 return 0;
}
