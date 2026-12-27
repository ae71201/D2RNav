// Act V only has four possible orientations. 111 and 112 have different
// waypoint grids even where their possible bounding rectangles overlap.
void calibrateSnow(){
 int2 q=stationPos;
 bool tundra=q.x>=9900;
 if(tundra?!inside(q,int2(10000,9480),int2(800,800)):!inside(q,int2(2200,3560),int2(1600,1600)))return;
 int2 d1=abs(q-snapBase(q,int2(19,29),40)),d2=abs(q-snapBase(q,int2(19,19),40));
 uint id=tundra?117:d1.y<d2.y?111:112;
 if(any((id==111?d1:d2)>6))return;
#ifdef WF_PIXEL_MAP
 if((fits(q,rect(id))&&fits(person,rect(id))))return;
#else
 if(fits(q,rect(id))&&fits(person,rect(id)))return;
#endif
 int best=-1;uint pick=iceRow;
 [loop]for(uint k=0;k<4;k+=stepOnce){
  int4 box=iceBox(k,id==117?2:id-111);
  if(WF_EITHER(!fits(q,box),!fits(person,box)))continue;
  int2 clearance=min(q-box.xy,box.xy+box.zw-q);
  int s=min(clearance.x,clearance.y)*4+int((k&1)==(iceRow&1));
  if(s>best){best=s;pick=k;}
 }
 if(best>=0){snowLayout(pick);savedIce=pick+1;}
}
void calibrate(uint a){
 if(WF_BOTH(WF_BOTH(a==2,stationAct==2),all(abs(stationPos-person)<=64)))recoverDesert(stationPos);
 if(a==3)calibrateKurast();
 if(a==4)calibrateHell();
 if(WF_BOTH(WF_BOTH(a==5,stationAct==5),all(abs(stationPos-person)<=64)))calibrateSnow();
}
