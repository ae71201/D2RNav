// Physical connections, independent of display labels and optional target slots.
// Compare the lower area ID first. Stairs can be traversed in either direction.
bool townArea(uint id){
 return WF_EITHER(WF_EITHER(WF_EITHER(id==1,id==40),id==75),WF_EITHER(id==103,id==109));
}
// These town departures have no fixed stair on either side. Keep the
// exception directional even though the physical connection is two-way.
bool townRedPortal(uint from,uint to){
 return WF_EITHER((WF_BOTH(from==1,to==39)),(WF_BOTH(from==109,(WF_EITHER(to==121,(WF_BOTH(to>=133,to<=136)))))));
}
bool stationArea(uint id){
 uint u=id>>5;
 uint bits=u==0?0x2800007au:u==1?0x2115d09u:u==2?0xbfc00u:u==3?0x86baca0u:2u;
 return (bits&(1u<<(id&31)))!=0;
}
bool connected(uint from,uint to){
#ifdef WF_PIXEL_MAP
 uint a=min(from,to),b=max(from,to),d=b-a;
 uint bank=a>>5;
 if(d==1u)return (((bank<3u?(bank<1u?4260495471u:(bank<2u?3242041119u:289929472u)):(bank<4u?241954736u:(bank<5u?15u:0u)))>>(a&31u))&1u)!=0u;
 if(d>=32u)return WF_EITHER((WF_BOTH(a==1u,b==39u)),(WF_BOTH(a==4u,b==38u)));
 // Sparse edge distances. The two offsets above 31 are handled above.
 // Only test the contiguous range containing the lower level.
 uint offsets=0u;
 if(a<=17u){
  if(WF_EITHER(a==0u,a-2u<3u))offsets=select(a==3u,0x4040u,0x40u);
  if(a-5u<3u)offsets=select(a==5u,0x20u,select(a==6u,0x4020u,0x80020u));
  if(a-9u<=3u)offsets=0x10u;
  if(a==17u)offsets=4u;
 }else if(a<=58u){
  if(a==40u)offsets=0x480u;
  if(a-41u<=1u)offsets=0x4000u;
  if(a-43u<=3u)offsets=select(a<45u,select(a==43u,0x80000u,0x200000u),select(a==45u,0x2000u,0x17f00000u));
  if(a==54u)offsets=0x100000u;
  if(a==55u)offsets=0x10u;
  if(a-57u<=1u)offsets=8u;
 }else if(a<=89u){
  if(a-66u<6u)offsets=1u<<((73u-a)&31u);
  if(a==76u)offsets=0x304u;
  if(a==78u)offsets=0x500u;
  if(a-80u<4u)offsets=select(a<82u,select(a==80u,0xd000u,0x18800u),select(a==82u,0x30000u,0x20000u));
  if(a==87u)offsets=8u;
  if(a==89u)offsets=4u;
 }else{
  if(a==109u)offsets=0xf001000u;
  if(a-111u<2u)offsets=0x4000u;
  if(WF_EITHER(WF_EITHER(a==113u,a==115u),a==118u))offsets=4u;
  if(a==117u)offsets=0x400u;
  if(a==120u)offsets=0x100u;
 }
 return ((offsets>>(d&31u))&1u)!=0u;
#else
 uint a=min(from,to),b=max(from,to);
 if(a<40){
  if(a==1)return b==2||townRedPortal(a,b);
  if(a<=7)return (a<7&&a!=4&&b==a+1)||b==a+(a<=4?6:5)||(a==3&&b==17)||(a==4&&b==38)||
     (a==6&&b==20)||(a==7&&b==26);
  if(a>=9&&a<=12)return b==a+4;
  if(a==17)return b==18||b==19;
  return ((a>=20&&a<25)||(a>=26&&a<37))&&b==a+1;
 }
 if(a<75){
  if(a==40)return b==41||b==47||b==50;
  if(a<=45)return (a<45&&b==a+1)||(a<=42&&b==a+14)||(a==43&&b==62)||
                      (a==44&&b==65)||(a==45&&b==58);
  if(a==46)return (b>=66&&b<=72)||b==74;
  if(a==54)return b==74;
  if(a>=66&&a<=72)return b==73;
  return (a==55&&b==59)||(a==57&&b==60)||(a==58&&b==61)||
         (((a>=47&&a<49)||(a>=50&&a<54)||a==56||(a>=62&&a<64))&&b==a+1);
 }
 if(a<103){
  if(a<=83)return (a<83&&b==a+1)||(a==76&&(b==78||b==84||b==85))||
      (a==78&&(b==86||b==88))||((a==80||a==81)&&b==92)||
      (a>=80&&a<=82&&(b==94+2*(a-80)||b==95+2*(a-80)))||(a==83&&b==100);
  if(a==86||a==88||a==92||a==100||a==101)return b==a+1;
  return (a==87&&b==90)||(a==89&&b==91);
 }
 if(a<=108)return a<108&&b==a+1;
 if(a==109)return b==110||townRedPortal(a,b);
 if(a==111||a==112||a==117)return b==a+1||b==(a==117?127:a+14);
 if(a==113||a==115||a==118)return b==a+1||b==a+2;
 if(a==120)return b==128;
 return (a==110||(a>=121&&a<124)||(a>=128&&a<132))&&b==a+1;
#endif
}

bool atExit(uint from,uint to,uint flags,int2 local){
 if(WF_BOTH(WF_BOTH(from==46,to>=66),to<=72))return all(abs(local-tombDoor(to))<=12);
 uint exact=(flags>>8)&~(flags>>16)&255;
 LOOP while(exact){
  uint i=firstbitlow(exact);exact&=exact-1;
  uint id=(WF_WORD(WF_IDS+(i>>2))>>(8*(i&3)))&255;
#ifdef WF_PIXEL_MAP
  if((id==to&&all(abs(local-unpack(WF_WORD(WF_POINTS+i)))<=12)))return true;
#else
  if(id==to&&all(abs(local-unpack(WF_WORD(WF_POINTS+i)))<=12))return true;
#endif
 }
 return false;
}

// A missed sample between a waypoint and a door can look like a transfer.
// Validate a real exit on the newly resolved map, even after a pending frame
// discarded the old public slots. A boss, chest or approximate gate won't do.
bool atResolvedExit(uint to){
#ifdef WF_PIXEL_MAP
 uint2 order=resolvedOrder;
#else
 uint2 order=uint2(routeIds(area),tailIds(area));
#endif
 LOOP for(uint i=0;i<WF_CAPACITY;i++){
#ifdef WF_PIXEL_MAP
  uint id=(select(i<4u,order.x,order.y)>>(8*(i&3)))&255;
#else
  uint id=(order[i>>2]>>(8*(i&3)))&255;
#endif
  if(WF_EITHER(WF_EITHER(!id,id>136),WF_EITHER((WF_BOTH(to,id!=to)),(approximate&(1u<<i)))))continue;
#ifdef WF_PIXEL_MAP
  uint p=cells[PIN_BASE+i];
#else
  uint p=i<4?pins[i&3]:extraPins[i&3];
#endif
  if(WF_BOTH(p,all(abs(person-orig-unpack(p-1))<=12)))return true;
 }
 return false;
}
