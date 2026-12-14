// Landing with the waypoint object still streaming. Compare the generated
// local tile coordinates only for a discontinuous move out of a town.
bool matchesSite(uint id){
 int2 p=person-orig;
 int2 grid=person%40;
 if(id>=42&&id<=44)return all(grid==19)&&all(p>=59)&&all(p<=339);
 if(id>=76&&id<=78){
   int2 v=p%160;
   // Main paths use one of the fixed clearing templates in a 160x160 tile.
   if(id==76)return (v.x==69&&(v.y==44||v.y==79||v.y==89))||(v.x==79&&v.y==84)||
       (v.x==99&&(v.y==79||v.y==84||v.y==89))||all(v==int2(104,54))||all(v==int2(109,64));
   if(id==77)return all(v==int2(59,89))||all(v==int2(64,59))||(v.x==89&&(v.y==44||v.y==64))||
       all(v==int2(94,59))||(v.x==99&&(v.y==49||v.y==84))||(v.x==104&&(v.y==69||v.y==79));
   return all(v==int2(29,44))||(v.x==44&&(v.y==59||v.y==94))||all(v==int2(59,99))||
       ((v.x==99||v.x==104)&&v.y==94)||all(v==int2(109,99));
 }
 if(id>=79&&id<=81)return all(p==kurastPreset(id,false));
 if(id==83)return all(p==int2(59,184));
 if(id==106){
  if(!(all(grid==int2(29,9))||all(grid==34))||any(p<40)||any(p>=span-40))return false;
  expectedMesaWP=0;
  shuffledExit();
  return all(person==expectedMesaWP);
 }
 if(id==111)return all(grid==int2(19,29));
 if(id==112||id==117)return all(grid==19);
 return false;
}
