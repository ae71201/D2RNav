// Call immediately after walkMaze on the owning lane. On an adaptive prefix
// another difficulty may still grow from the same rng and room/link arrays.
// Only borrow link rows' zw: 64..79 candidate bits, 80..127 shuffle and tags.
uint portalBase(uint a){
 if(a<40u)return a<=12u?52u:a<28u?108u:a==28u?167u:a<=31u?205u:257u;
 if(a<75u)return a<=49u||a==65u?301u:a>=62u&&a<=64u?481u:413u;
 if(a<107u)return a<=89u?664u:a==92u?704u:753u;
 return a==107u?836u:a<=118u?1002u:a==133u?108u:1058u;
}
// LvlPrest.Files for ordinary rooms, in west/east/south/north mask order.
// The low 10 and high 5 entries each occupy three bits per mask.
uint portalCounts(uint base,uint m){
 if(base==481u)return m<=10u?(0x1b59b389u>>(3u*(m-1u)))&7u:(0x4daeu>>(3u*(m-11u)))&7u;
 if(base==413u)return m==4u||m==5u||m==10u?4u:3u;
 if(base==205u&&m==15u)return 5u;
 if(base>=167u&&base<=257u)return 4u;
 return base==664u||base>=1002u?3u:2u;
}
uint portalSpecialFile(uint d,uint draw){
 if(d==167u)return court;
 if(d-83u<12u||d-291u<4u||d-444u<8u||d==852u||d-1074u<8u)return draw&1u;
 if(d-288u<2u||d==856u)return draw&3u;
 if(d-695u<8u)return draw%3u;
 // 336 is explicitly file zero, despite two listed files.
 return 0u;
}
uint portalScan(uint d,uint f){
 // Only scanned presets can spend level draws on optional DS1 units.
 if(d==226u)return 1u;
 if(d==446u&&f==0u)return 13u;
 if(d==447u&&f==1u)return 4u;
 return d==791u?3u:0u;
}
void choosePortals(int2 low,uint3 leaves,uint3 proposal,bool adaptive){
 if(!walkWidth||nroom>48u)return;
 uint2 trial=rng;
 uint base=portalBase(area),total=nroom;
 uint3 stop=0xffffffffu,preset=0u;
 uint upAt=0u,wpAt=0u,appended=0u;
 uint pitch=uint(walkPitch.x);
 uint draws=max(walkPitch.x,walkPitch.y)<=60?1u:pitch==120u?9u:4u;
 bool themes=area!=8u&&base!=481u&&base<836u;
 if(adaptive){
  uint turn=roll(trial)&3u;
  stop.x=walkIndex(unpack(proposal.x-1u)/int(pitch));
  if(proposal.y)stop.y=walkIndex(unpack(proposal.y-1u)/int(pitch));
  if(area==101u){
   stop.z=stop.y;
   stop.y=walkIndex(unpack(proposal.z-1u)/int(pitch));
  }
  // Crypt/Mausoleum omit their treasure pin. Recover its actual room.
  if(area<=19u){
   if(leaves.y)stop.y=walkIndex(cell((leaves.y>>2u)-1u)+stepDir(leaves.y&3u)-low);
   else{
    uint wanted=maskFor((turn+2u)&3u);
    LOOP for(int r=int(nroom)-1;r>=0;r-=int(stepOnce)){
     uint id=walkIndex(cell(r)-low);
     if(walkBits(id)==wanted){stop.y=id;break;}
    }
   }
  }
  uint second=area==18u?147u:area==19u?151u:area<100u?143u:area==100u?788u:792u;
  preset=uint3(area<100u?139u:784u,second,788u);
  UNROLL for(uint j=0u;j<3u;j++){
   if(stop[j]!=0xffffffffu)preset[j]+=uint(firstbitlow(walkBits(stop[j])));
  }
 }
 LOOP for(uint k=0u;k<16u;k+=stepOnce){
  WORK_AT(64u+k).zw=0u;
  WORK_AT(80u+k).z=k;
 }
 LOOP for(uint i=0u;i<nroom;i+=stepOnce){
  uint id=walkIndex(cell(i)-low),m=walkBits(id),d=WORK_AT(64u+i).y;
  if(adaptive){
   if(id==stop.x){d=preset.x;upAt=i+1u;}
   else if(id==stop.y){d=preset.y;wpAt=i+1u;}
   else if(id==stop.z)d=preset.z;
  }
  if(!d&&themes)WORK_AT(64u+m).zw|=uint2(i<32u,i>=32u)*(1u<<(i&31u));
  WORK_AT(80u+i).w=(id<<16u)|(m<<12u)|d;
 }
 if(adaptive){
  // A failed extension costs one draw too. Earlier stops were skipped.
  uint attempts=0u;
  UNROLL for(uint j=0u;j<3u;j++){
   uint parent=leaves[j]>>2u;
   if(parent){
    total++;
    attempts+=nroom+1u-parent;
    if(j>0u&&upAt>parent)attempts--;
    if(j>1u&&wpAt>parent)attempts--;
    // All appended adaptive stops are single-file, processed newest first.
    portalWrite(stop[j],preset[j],0u);
    appended+=1u+draws+portalScan(preset[j],0u);
   }
  }
  LOOP for(uint k=0u;k<attempts;k+=stepOnce)roll(trial);
 }
 if(themes){
  uint slot=roll(trial)%15u;
  LOOP for(uint j=0u;j<15u;j+=stepOnce){
   uint a=80u+roll(trial)%15u;
   uint b=80u+roll(trial)%15u;
   uint tmp=WORK_AT(a).z;
   WORK_AT(a).z=WORK_AT(b).z;
   WORK_AT(b).z=tmp;
  }
  uint quota=max(2u,total/5u+1u);
  LOOP for(uint t=0u;t<2u*total&&quota;t+=stepOnce){
   uint m=WORK_AT(80u+slot).z;
   slot=slot==14u?0u:slot+1u;
   uint2 bits=WORK_AT(64u+m).zw;
   if(!(bits.x|bits.y))continue;
   uint chosen=uint(firstbithigh(bits.y?bits.y:bits.x))+(bits.y?32u:0u);
   WORK_AT(64u+m).zw=bits^(uint2(chosen<32u,chosen>=32u)*(1u<<(chosen&31u)));
   WORK_AT(80u+chosen).w|=base+15u+m;
   quota--;
  }
 }
 LOOP for(uint k=0u;k<appended;k+=stepOnce)roll(trial);
 uint seen=0u;
 LOOP for(int r=int(nroom)-1;r>=0;r-=int(stepOnce)){
  uint info=WORK_AT(80u+r).w;
  uint d=info&4095u,m=(info>>12u)&15u;
  // Only Barracks court has Files=0. Pinning 336 to zero still consumes a draw.
  uint draw=0u;
  if(d!=167u)draw=roll(trial);
  uint f=0u;
  if(!d){
   d=base+m;
   uint n=portalCounts(base,m),bit=1u<<m;
   uint current=WORK_AT(80u+m).z;
   if(!(seen&bit)){
    seen|=bit;
    current=roll(trial)%n;
   }
   f=current+1u==n?0u:current+1u;
   WORK_AT(80u+m).z=f;
  }else f=portalSpecialFile(d,draw);
  portalWrite(info>>16u,d,f);
  uint skip=draws+portalScan(d,f);
  LOOP for(uint k=0u;k<skip;k+=stepOnce)roll(trial);
 }
}
