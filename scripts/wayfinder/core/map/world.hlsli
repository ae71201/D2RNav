static uint boss,staff,roomType;
static const uint aXY[137]={0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,327685000u,301470600u,285741560u,270012520u,243797880u,233312120u,327692500u,327687500u,425991500u,524295500u,327690000u,366683920u,432219920u,497755920u,563291920u,327695000u,425999000u,524303000u,622607000u,720911000u,819215000u,917519000u,327697500u,426001500u,524305500u,327700000u,327702500u,426006500u,524310500u,622614500u,720918500u,819222500u,917526500u,1015830500u,327705000u,327685000u,264770440u,243799240u,201855880u,180884320u,159912800u,138941280u,133698480u,112726920u,327687500u,425991500u,327690000u,425994000u,524298000u,622602000u,720906000u,766781200u,327692500u,425996500u,327695000u,368327320u,408959640u,449591960u,490224280u,530856600u,327697500u,426001500u,524305500u,327685000u,317199400u,338170840u,348656920u,367008980u,327687500u,327685000u,327683800u,317197240u,285739640u,327690000u,425994000u,479733520u,578037520u,621291280u,680273680u,778577680u,821831440u,863774480u,905389840u,964372240u,327692500u,387985620u,486289620u,584593620u,682897620u,781201620u,879505620u,327695000u,377502360u,491540000u,557076000u,945049120u,327705000u};
static const uint aWH[137]={0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,0u,18350360u,26214800u,26214800u,26214800u,26214800u,10485920u,26214800u,65537000u,65537000u,65537000u,6226000u,32768500u,32768500u,32768500u,32768500u,65537000u,65537000u,65537000u,65537000u,65537000u,65537000u,65537000u,65537000u,65537000u,65537000u,65537000u,65537000u,65537000u,65537000u,65537000u,65537000u,65537000u,65537000u,15401120u,65537000u,15728960u,62914880u,62914880u,62914880u,20971920u,20971920u,20971920u,5243120u,20971840u,65537000u,65537000u,65537000u,65537000u,65537000u,65537000u,13107400u,13107400u,65537000u,7209050u,7864440u,7864440u,7864440u,7864440u,7864440u,7864440u,65537000u,65537000u,9502925u,7864480u,20971920u,26214720u,20971920u,70779480u,39322200u,13107400u,15729840u,20972320u,52429120u,65537000u,20971840u,65537000u,10485920u,20972320u,65537000u,10485920u,9175140u,8847470u,26214800u,26214800u,27525540u,65537000u,65537000u,65537000u,65537000u,65537000u,65537000u,17039560u,18022675u,65537000u,26214800u,65537000u,15728855u};
static const uint mInfo[137]={0u,0u,0u,0u,0u,0u,0u,0u,7864579u,7865347u,7865859u,7865347u,7865347u,7864579u,7864579u,7864579u,7864579u,0u,2630660u,2630660u,0u,2627588u,2626564u,2625540u,2624516u,2622980u,0u,0u,3279367u,3935240u,3935752u,3936264u,0u,0u,3935242u,3935754u,3936266u,3936778u,0u,0u,0u,0u,0u,0u,0u,0u,0u,3933709u,3935245u,3935757u,0u,5243918u,5243919u,5243919u,5243919u,5243921u,5244433u,5244433u,5245969u,5243921u,5244433u,5244433u,3281426u,3280402u,3279378u,3934733u,5244433u,5244433u,5244433u,5244433u,5244433u,5244433u,5244433u,0u,3947795u,0u,0u,0u,0u,0u,0u,0u,0u,0u,5243927u,5243927u,4588568u,4588568u,4588568u,4588568u,4588568u,4588568u,3940377u,3933721u,0u,0u,0u,0u,0u,0u,3936278u,3944470u,0u,0u,0u,0u,0u,7865884u,0u,0u,0u,0u,0u,5245473u,20971809u,5245473u,10486049u,0u,5246753u,10486049u,0u,0u,13108256u,13108256u,0u,7865123u,7865123u,7865123u,5245218u,5245218u,5245218u,0u,5245218u,2630660u,0u,7865123u,0u};
static const uint pieceTable[272]={0u,16843009u,33686018u,33686018u,33686018u,33686018u,514u,50397440u,33751811u,33686018u,67371522u,84017666u,50463237u,50529027u,50529027u,50529027u,50529027u,33686018u,33686018u,33686018u,50463234u,50529027u,50529027u,33751811u,33686018u,33686018u,33686018u,50529026u,50529027u,50529027u,50529027u,33686018u,33686018u,33686018u,33686018u,33686018u,33686018u,100794882u,34080775u,50463234u,33686018u,66050u,67372036u,67372036u,67372036u,33817604u,33686018u,33686018u,33686018u,33686018u,33686018u,67371522u,67372036u,67372036u,67372036u,33686025u,33686018u,33686018u,33686018u,33686018u,33686018u,33686018u,33686018u,33686018u,67371522u,67372036u,67372036u,67372036u,33686020u,33686018u,33686018u,33686018u,50463748u,33751811u,33686018u,50528258u,50529027u,50529027u,50529027u,33686019u,33686018u,33686018u,33686018u,202050058u,235867661u,319951120u,33686036u,33686018u,50528770u,370475779u,33691671u,33686018u,33686018u,33686018u,131840u,131585u,131074u,33686020u,67242245u,33686532u,33686018u,17041673u,67240450u,16843266u,17040385u,67174657u,16843009u,33686017u,33686018u,33686018u,33686018u,471538201u,538910237u,33686018u,572596513u,623124771u,33686018u,33686018u,656877094u,33686018u,33686018u,16843269u,16843525u,84216069u,707340292u,774712363u,33686063u,33697794u,512u,512u,0u,33686016u,16843266u,16843009u,16843009u,16845057u,33686017u,33686018u,33686018u,33686018u,33686018u,33686018u,33686018u,33554434u,33686018u,33686018u,33686018u,33686018u,33686018u,33686018u,33686018u,50529026u,33686019u,67240450u,50397443u,33751811u,33686018u,2u,67372041u,50528515u,33686018u,514u,67305737u,33686018u,822215170u,838926593u,16843009u,16843009u,16843009u,16843009u,33686018u,33686018u,33686018u,855769602u,926299444u,87701816u,50529029u,50529027u,50529027u,50529027u,33686018u,33686018u,33686018u,989987330u,1044200252u,37634111u,33686018u,50529025u,50529027u,50529027u,50529027u,50529027u,33686019u,33686018u,33686018u,33686018u,1145258561u,1162035719u,33686018u,16908802u,16843009u,16843009u,50397441u,151587081u,151587081u,67242249u,151258116u,16843009u,16843009u,50529026u,50529027u,50529027u,50529027u,33686019u,50528772u,33686275u,33686020u,33686018u,33686018u,33686018u,16843266u,33686018u,33686018u,33686274u,33686017u,33686019u,33686018u,33686018u,16908802u,50529027u,33751811u,33686019u,33686018u,33686018u,67240450u,151585796u,67372036u,33686532u,197376u,33686016u,33686018u,131586u,33686018u,33686018u,131586u,33686018u,50463234u,33686018u,33686018u,33686018u,16908802u,16843009u,16843009u,16843009u,1195770113u,1263159624u,1330531660u,33706320u,33686018u,67371522u,50529541u,33686275u,33686018u,50529026u,16974595u,16843009u,16843009u,16843009u,1397883137u,1465275732u,33708376u,514u};
static const uint pieceData[90]={0u,3u,1u,2u,4u,6u,9u,17u,25u,5u,33u,41u,49u,58u,65u,73u,81u,89u,97u,105u,113u,16506u,17546u,19602u,2643106u,23730u,25794u,27858u,29922u,31986u,34050u,36114u,38178u,305u,313u,321u,329u,337u,345u,353u,361u,369u,377u,385u,393u,401u,409u,417u,425u,7396787u,7793099u,8189411u,8323579u,8190459u,8587787u,8851995u,9378347u,9774659u,9901659u,609u,617u,625u,633u,641u,649u,657u,665u,673u,681u,689u,697u,705u,713u,721u,729u,737u,745u,753u,761u,769u,777u,785u,103194u,105258u,76602u,106306u,108362u,109394u,106298u,110426u};
static const uint coordinates[108]={0u,720917u,720916u,1310731u,524308u,1179668u,2490398u,2490413u,983065u,1638415u,1966095u,1179685u,1507338u,524313u,2490376u,4718592u,4390912u,983052u,67u,57u,3604532u,4259902u,327717u,327707u,3932202u,3276837u,1966142u,983102u,1966102u,3276842u,4390962u,3080237u,2424852u,3735557u,1441817u,1769492u,4390942u,2752547u,2818091u,2490411u,1179701u,2818086u,3801106u,1507371u,2818071u,327706u,327701u,1310736u,1638416u,1310747u,1638427u,1310737u,1638422u,1966090u,3014675u,3997750u,720945u,3407898u,3801111u,4128813u,720939u,2687019u,720929u,720919u,2687009u,2686999u,2031659u,3211310u,1245230u,3211285u,1245205u,1900565u,1572910u,1245210u,1245215u,3211295u,1376307u,1376277u,3342357u,1966110u,1966115u,2293790u,393246u,1966091u,720926u,2293771u,1966086u,393271u,1310730u,2293770u,1638410u,4259875u,1638459u,59u,3604520u,1835059u,1507349u,1507364u,2490419u,720915u,2031680u,3866635u,1572880u,1048595u,393245u,3866640u,1245200u,1048635u};

uint pieceInfo(uint i){return pieceData[(pieceTable[i>>2]>>(8u*(i&3)))&255u];}
uint getOffset(uint i,uint j){return coordinates[(pieceInfo(i)>>(3+7*(j&3)))&127];}

#include "targets.hlsli"
void tombRoll(inout uint2 r){
 LOOP for(uint k=0;k<24;k++){boss=66+roll(r)%7;staff=66+roll(r)%7;if(boss!=staff)break;}
}
uint getBest(uint side){
 int peak=-1000,anchorRoom=-1;
 int2 vec=stepDir(side);
 LOOP for(int i=int(nroom)-1;i>=0;i--){
  int2 v=cell(i);int val=v.x*vec.x+v.y*vec.y;
  if(val<=peak||working[64+i].y||(working[64+i].x&maskFor(side)))continue;
  roll(rng);
  if(!occupied(v+vec)){peak=val;anchorRoom=i;}
 }
 return uint(anchorRoom);
}
void worldMaze(){
 uint info=mInfo[area],want=(info>>8)&255,size=info>>16;
 roomType=info&255;
 rng=levelRng(area);
 nroom=1;working[0]=uint4(0,0,newRoom(rng));working[64]=0;
 uint turn=0,sewer=0,bridge=0;
 bool tomb=roomType==17,stone=roomType==34;
 if(area==boss)want*=3;
 if(area==staff)want*=2;
 if(tomb||stone){
  uint axis=roll(rng)&3;
  LOOP for(uint k=0;k<3;k++)grow(0,(axis+k)&3,true);
  uint rem=(axis+3)&3;
  working[64].y=stone?(rem==0?1075:rem==1?1077:rem==2?1076:1074):(rem==0?447:rem==1?444:rem==2?446:445);
  turn=rem==0?2:rem==1?3:rem==2?0:1;
 }else if(roomType!=28&&area!=133){
  uint side=area==92?4:1;
  LOOP for(uint k=0;k<4*side-1;k++){uint tail=nroom-1;grow(tail,(1+4-k/side)&3,true);}
  joinRooms(nroom-1,0,2);
  if(area==92){
   LOOP for(uint z=0;z<4;z++){
    uint mask=z<2?5+z:7+z;
    LOOP for(int i=int(nroom)-1;i>=0;i--)if(working[64+i].x==mask&&!working[64+i].y){working[64+i].y=735+z;break;}
   }
  }
 }
 LOOP for(uint t=0;nroom<want&&t<2048;t++){
  uint at=nroom-1-roll(rng)%nroom;
  uint side=roomRoll(at)&3;
  if(!working[64+at].y)grow(at,side,true);
 }
 if(nroom!=want)return;
 if(roomType==13)sewer=((roll(rng)&1)*2)+1;
 if(!tomb&&roomType!=28)turn=roll(rng)&3;
 if(area==47){
  LOOP for(uint k=0;k<2;k++){
   uint from=getBest(k+1);if(from>=nroom)return;
   if(!grow(from,k+1,true))return;
   from=nroom-1;if(!grow(from,k+1,true))return;
   from=nroom-1;if(!grow(from,k?sewer:0,false))return;
   working[64+nroom-1].y=k?336:333;
   if(k){from=nroom-1;grow(from,sewer,false);}
  }
 }
 if(area==107){
  uint a=getBest(3);if(a>=nroom||!grow(a,3,false))return;
  working[64+nroom-1].y=852;
  uint b=getBest(1);if(b>=nroom||!grow(b,1,false))return;
  working[64+nroom-1].y=855;
  LOOP for(uint j=0;j<2;j++){uint t=nroom-1;grow(t,1,false);working[64+nroom-1].y=856;}
  bridge=nroom-1;
  turn=roll(rng)&1;
 }
 uint n=0;
 LOOP for(uint j=0;j<5;j++){
  uint fam=0;
  if(area==47)fam=j==0?337:0;
  else if(area==48)fam=j==0?332:j==1?345:j==2?337:0;
  else if(area==49||area==65)fam=j==0?332:j==1?(area==49?341:349):0;
  else if(area>=55&&area<=58)fam=j==0?448:area==57&&j==1?476:0;
  else if(area==59)fam=j==0?472:j==1?464:j==2?452:0;
  else if(area==60)fam=j==0?456:0;
  else if(area>=66&&area<=72)fam=j==0?(area==boss?460:472):area==staff&&j==1?468:0;
  else if(area==62||area==63)fam=j==0?501:j==1?497:0;
  else if(area==64){fam=j==0?509:j==1?505:j==2?497:0;if(j==1)turn=3;}
  else if(area>=86&&area<=89)fam=j==0?695:j==1?699:0;
  else if(area==92)fam=j==0?739:j==1?743:0;
  else if(area==100||area==101)fam=j==0?784:j==1?(area==101?792:788):j==2&&area==101?788:0;
  else if(area==107)fam=j==0?(turn?854:853):0;
  else if(roomType==33)fam=j<3?1018+4*j:j==3?(area==115?1030:1034):area==115?1034:0;
  else if(stone)fam=j==0?1078:j==1&&area==129?1082:0;
  else if(area==133)fam=j==0?139:j==1?151:0;
  if(!fam)break;
  uint dir=(turn+3)&3;
  uint special=fam+(((fam>=1034?0x3120u:0x0213u)>>(turn*4))&15);
  if(area==64&&j<2){special=fam;dir=j+1;}
  if(area==107){special=fam;dir=turn?0:2;}
  uint mask=maskFor((dir+2)&3);
  int chosenRoom=-1;
  LOOP for(int i=int(nroom)-1;i>=0;i--)if(!working[64+i].y&&working[64+i].x==mask){chosenRoom=i;break;}
  if(chosenRoom<0){
   LOOP for(int k=int(nroom)-1;k>=0;k--){
    if(working[64+k].y)continue;
    if(grow(k,dir,false)){chosenRoom=int(nroom)-1;break;}
   }
  }
  if(chosenRoom<0)return;
  working[64+chosenRoom].y=special;
  turn=(turn+1)&3;
 }
 int2 lo=0,hi=0;
 LOOP for(uint r=0;r<nroom;r++){lo=min(lo,cell(r));hi=max(hi,cell(r));}
 if(area==107){
  lo.x--;hi+=1;
  orig=int2(7740,5600)+(lo-cell(bridge))*120;
  span=(hi-lo+1)*120;
  pin(108,7800-orig.x,0);
  LOOP for(int y=0;y<32;y++)working[160+y].x=0;
  LOOP for(uint h=0;h<nroom;h++){
   int2 p=cell(h)+15;
   if(h==bridge)working[160+p.y].x|=1u<<p.x;
   else LOOP for(int y=-1;y<=1;y++)working[160+p.y+y].x|=7u<<(p.x-1);
  }
  uint cellsUsed=0;
  LOOP for(int y=0;y<32;y++)cellsUsed+=countbits(working[160+y].x);
  uint steps=8*(nroom-1)+10*(cellsUsed-nroom);
  LOOP for(uint z=0;z<steps&&z<900;z++)roll(rng);
 }
 if(tomb||roomType==24) {
  uint slot=roll(rng)%15;
  LOOP for(uint i=0;i<15;i++)working[128+i]=uint4(i,0,0,0);
  LOOP for(uint i=0;i<15;i++){
   uint a=roll(rng)%15;uint b=roll(rng)%15;
   uint v=working[128+a].x;working[128+a].x=working[128+b].x;working[128+b].x=v;
  }
  uint need=max(2u,nroom/5+1);
  LOOP for(uint k=0;k<nroom*2&&need;k++){
   uint target=working[128+slot].x;
   LOOP for(int i=int(nroom)-1;i>=0;i--)if(!working[64+i].y&&working[64+i].x==target){working[64+i].y=1;need--;break;}
   slot=(slot+1)%15;
  }
 }
 uint seenMask=0;
 LOOP for(int i=int(nroom)-1;i>=0;i--){
  uint mask=working[64+i].x,d=working[64+i].y;
  uint raw=roll(rng);uint file=area==47&&d<=336?0:raw%max(1u,(pieceInfo(d)&7));
  if(!d&&!(seenMask&(1u<<mask))){seenMask|=1u<<mask;roll(rng);}
  int2 base=(cell(i)-lo)*int(size),p=base+unpack(getOffset(d,file));
  if(d>=332&&d<=336)mark(area==47?40:area==65?44:area-1,p);
  if(d>=337&&d<=340)mark(area+1,p);
  if(d>=341&&d<=344)mark(157,p);
  if(d>=444&&d<=447)mark(area==55?41:area==56?42:area==57?56:area==58?45:area==59?55:area==60?57:46,p);
  if(d>=448&&d<=451)mark(area==55?59:area==56?57:area==57?60:61,p);
  if(d>=456&&d<=459)mark(158,p);
  if(d>=460&&d<=463)mark(159,p);
  if(d>=472&&d<=475)mark(156,p);
  if(d>=497&&d<=500)mark(area==62?43:area-1,p);
  if(d>=501&&d<=504)mark(area+1,p);
  if(d==509)mark(160,p);
  if(d>=695&&d<=698)mark(area==86||area==88?78:area-1,p);
  if(d>=699&&d<=702)mark(area==87?90:area==89?91:area+1,p);
  if(d>=735&&d<=738)mark(d<=736?81:80,p);
  if(d>=739&&d<=742)mark(93,p);
  if(d>=784&&d<=787)mark(area==100?83:100,p);
  if(d>=788&&d<=791)mark(area+1,p);
  if(d==852)mark(106,base+(file?int2(20,50):int2(40,30)));
  if(d==853||d==854)mark(161,base+int2(d==853?61:41,55));
  if(d>=1018&&d<=1021)mark(area==113?112:area==115?113:117,p);
  if(d>=1022&&d<=1025)mark(area==113?115:area==115?117:120,p);
  if(d>=1026&&d<=1029)mark(area+1,p);
  if(d>=1074&&d<=1077)mark(area==128?120:area-1,p);
  if(d>=1078&&d<=1081)mark(area+1,p);
  if(d>=151&&d<=154)mark(156,p);
  LOOP for(uint k=0;k<(size==120?9:size>60?4:1);k++)roll(rng);
 }
}
static uint2 jungleState;

int4 rect(uint k){return asint(working[200+k]);}
void setRect(uint k,int2 xy,int2 wh){working[200+k]=asuint(int4(xy,wh));}
#include "atlas.hlsli"
static uint sandRow,sandTail,iceRow;
static uint savedSand,forestKey,savedIce;
static int2 gateHint,riverHint;
static int2 desertA,desertB;
int2 fromAtlas(uint u){return int2(u&255,(u>>8)&255)*40;}
int2 desertOrigin(uint row,uint j){
 uint u=fetch_sandXY(4*row+(j>>1));
 return fromAtlas(u>>(16*(j&1)));
}
void sandLayout(uint row){
 sandRow=row;
 LOOP for(uint i=0;i<5;i++)setRect(41+i,desertOrigin(row,i==4?i+sandTail:i),unpack(aWH[41+i]));
}
int4 iceBox(uint row,uint i){
 uint v=fetch_iceXY(row*3+i);
 return int4(fromAtlas(v),v>>16?int2(800,320):int2(320,800));
}
void snowLayout(uint row){
 iceRow=row;
 [unroll]for(uint i=0;i<3;i++){
  int4 b=iceBox(row,i);setRect(i==2?117:111+i,b.xy,b.zw);
 }
}
void cityLayout(int2 xy){
 setRect(79,xy,int2(400,320));setRect(80,xy-int2(0,320),int2(400,320));
 setRect(81,xy-int2(0,640),int2(400,320));setRect(82,xy+int2(80,-720),int2(240,80));
 setRect(83,xy+int2(40,-1040),int2(320,320));
}
void treeLayout(uint key){
 uint packed=fetch_trees(key);
 int2 b=fromAtlas(packed),c=fromAtlas(packed>>16);
 working[395]=uint4(5000,4040,0,0);
 working[396]=uint4(b,key/10,0);working[397]=uint4(c,key%5,(key%10)/5);
 bool swap=b.y<c.y;working[398].x=swap?1:2;
 setRect(76,int2(5000,4040),int2(320,960));
 setRect(77,swap?c:b,int2(320,960));setRect(78,swap?b:c,int2(320,960));
 cityLayout(rect(78).xy-int2(40,320));
}
// The only seed work for world coordinates is selecting the atlas index.
void layoutAct(uint act){
 if(act==2)loadAtlas2();else if(act==3)loadAtlas3();else if(act==4)loadAtlas4();else loadAtlas5();
 uint2 r=uint2(game,666);roll(r);
 if(act==2){
  tombRoll(r);
  setRect(40,int2(5000,5000),unpack(aWH[40]));
  uint k=roll(r)&1;
  [unroll]for(uint i=0;i<3;i++)k=k*8+(roll(r)&7);
  sandTail=(roll(r)&7)>>1;
  sandLayout(savedSand?savedSand-1:(fetch_sandIndex(k>>1)>>(16*(k&1)))&65535);
 }else if(act==3){
  roll(r);roll(r);uint head=10*(roll(r)%5);
  uint k=0;
  LOOP for(uint i=0;i<39;i++){
   uint parent=roll(r)&1;k=head+parent*5+roll(r)%5;
   if(fetch_trees(k))break;
  }
  jungleState=r;treeLayout(forestKey?forestKey-1:fetch_trees(k)?k:0);
 }else if(act==4){
  setRect(103,int2(5000,5000),unpack(aWH[103]));
  uint k=roll(r)&1;
  [unroll]for(uint i=0;i<2;i++)k=k*4+(roll(r)&3);
  [unroll]for(uint j=0;j<3;j++)setRect(104+j,fromAtlas(fetch_hellXY(k*3+j)),unpack(aWH[104+j]));
 }else if(act==5){
  uint k=roll(r)&1;k|=(roll(r)&1)<<1;snowLayout(savedIce?savedIce-1:k);
 }
}
bool desertContains(int2 xy,int2 base){
 int2 local=xy-base;return all(local>=59)&&all(local<=339);
}
void recoverDesert(int2 station){
 if(any(station<3000)||any(station>7000))return;
 int2 q=int2(round(float2(station-19)/40.))*40+19;
 if(any(abs(q-station)>6))return;
 bool fitsSeed=false;
 [unroll]for(uint i=42;i<=44;i++)if(desertContains(q,rect(i).xy)&&inside(person,rect(i).xy,rect(i).zw))fitsSeed=true;
 bool history=desertA.x!=0&&any(desertA!=q);
 if(!fitsSeed||history){
  int best=-1;uint bestRow=sandRow;
  LOOP for(uint j=0;j<NSAND;j++){
   int score=0;bool ok=false;
   [unroll]for(uint i=1;i<=3;i++){
    int2 b=desertOrigin(j,i);
    if(desertContains(q,b)&&inside(person,b,int2(400,400))){score+=4-int(i);ok=true;}
    if(history&&desertContains(desertA,b))score+=32;
    if(desertB.x&&any(desertB!=q)&&desertContains(desertB,b))score+=32;
    if(all(b==rect(i+41).xy))score++;
   }
   if(j==sandRow)score+=12;
   if(ok&&score>best){best=score;bestRow=j;}
  }
  if(best>=0&&bestRow!=sandRow){sandLayout(bestRow);savedSand=bestRow+1;}
 }
 if(any(desertA!=q)){desertB=desertA;desertA=q;}
}

void hellGate(uint id);
void gate(uint id){
 if(area>=103&&area<=106){hellGate(id);return;}
 int4 b=rect(id);
 int2 lo=max(orig,b.xy),hi=min(orig+span,b.xy+b.zw);
 if(any(hi<lo)||all(hi==lo))return;
 assignTarget(id,(lo+hi)/2-orig,true);
}

static const uint bkey[136]={694241822u,711018792u,726763816u,745138724u,1778386582u,693209000u,715229732u,732054820u,746226968u,1778386208u,698451880u,709985572u,726813220u,746170904u,694241192u,710035752u,727796248u,746170664u,1778387358u,693209630u,709986852u,732006948u,746169636u,711100964u,727795988u,745138472u,715229480u,726762788u,1778386984u,711100712u,726763796u,748808740u,714245412u,732005908u,748807460u,714164772u,730940968u,745137704u,726764056u,711019044u,730941736u,726812968u,746228248u,697469470u,710034964u,731023896u,748807700u,697386920u,714245672u,730940948u,746169896u,697387550u,715228712u,732005668u,711017764u,745138712u,731022628u,745137684u,694323742u,715278612u,732054808u,727878168u,746170644u,698501032u,714245400u,727877140u,748808468u,748807720u,745138452u,711100692u,731023636u,709986580u,726764068u,714163492u,732005928u,746226980u,711099924u,726812948u,727794980u,748807448u,732006696u,714164520u,709986600u,715277604u,726811928u,730941988u,693258782u,715278872u,727877908u,746227988u,732055060u,746169624u,746170916u,711018024u,714246680u,726812180u,693258152u,709986840u,727796008u,746228008u,726763048u,745137444u,715277844u,730940696u,731022868u,714163752u,731022888u,727878180u,711019032u,727876888u,732055080u,730940708u,710036004u,748808488u,746227220u,715228452u,715277592u,731022616u,710035992u,732056088u,732005656u,714246420u,715228440u,727877928u,746228260u,709985832u,727796260u,714245652u,715277864u,710035732u,711018772u,714163480u,727795240u,726813208u,711100952u,732055828u};
static const uint bval[136]={0u,1u,2u,3u,4u,5u,6u,7u,8u,9u,10u,11u,7u,12u,13u,14u,12u,1u,15u,16u,3u,6u,17u,18u,19u,2u,20u,11u,21u,22u,23u,6u,14u,12u,24u,25u,26u,8u,27u,28u,29u,14u,30u,31u,17u,20u,12u,32u,22u,19u,33u,34u,30u,24u,17u,27u,14u,35u,36u,25u,3u,30u,19u,37u,2u,33u,38u,30u,23u,26u,29u,23u,3u,39u,30u,40u,33u,39u,17u,27u,20u,29u,2u,7u,11u,25u,41u,6u,26u,26u,28u,35u,28u,33u,20u,17u,42u,27u,1u,22u,8u,11u,28u,23u,1u,26u,22u,18u,12u,8u,18u,39u,7u,20u,33u,24u,3u,2u,24u,6u,27u,29u,27u,22u,18u,8u,28u,1u,18u,39u,19u,23u,33u,24u,30u,25u};
static const uint layoutInfo[129]={16777226u,50529026u,67306243u,16777228u,50529026u,117835011u,50855947u,50529027u,117835011u,50855948u,50529027u,151192323u,50331656u,50529034u,1795u,202047498u,202116108u,117637894u,50331658u,50529027u,218301187u,51249164u,50529027u,151192323u,84410379u,50529030u,117637891u,51314696u,50529027u,1795u,202375177u,202116108u,285410054u,51511306u,50529027u,117637891u,16777227u,50529026u,285410051u,319815690u,202116116u,117637894u,51249163u,50529027u,117835011u,50331656u,50529027u,5379u,50855946u,50529027u,67306243u,17694731u,50529026u,117637891u,83886091u,50529030u,151192323u,16777226u,50529026u,117571843u,50331659u,50529027u,285607171u,50331656u,51774211u,1795u,83886090u,50529030u,117835011u,50855947u,50529027u,117571843u,51249164u,50529027u,285410051u,50331659u,50529027u,151126275u,83886092u,50529030u,117571843u,50855948u,50529027u,285410051u,16777227u,50529026u,151192323u,50331660u,50529027u,119019267u,83886091u,50529030u,285410051u,50331657u,50529027u,67503363u,202375178u,202116108u,117571846u,385875980u,50529048u,117637891u,50331658u,50529027u,67240195u,17301515u,50529026u,117637891u,83886089u,50529030u,67306243u,202375177u,202116108u,151192326u,50331659u,50529027u,285344003u,51249163u,50529027u,117571843u,84803595u,50529030u,117637891u,51249162u,50529027u,67306243u,202965002u,202116108u,117637894u};
static const uint rows10[130]={1644270081u,1644257793u,1644257793u,1644257793u,2717999617u,53761u,0u,0u,0u,1912668160u,49665u,0u,0u,0u,1912668160u,20993u,0u,0u,0u,1912668160u,86529u,65537u,65537u,1107423745u,2986426881u,20993u,0u,0u,0u,3791716352u,20993u,0u,0u,0u,4060151808u,1107395073u,1107378689u,1107378689u,1107378689u,2986426881u,3523318273u,1644290561u,1644257793u,1644257793u,2717999617u,1107395073u,1107378689u,1107378689u,3254862337u,2986471937u,22017u,0u,0u,0u,1912668160u,3523318273u,1644290561u,1644257793u,1644257793u,1644257793u,20993u,0u,0u,0u,65536u,3254878721u,1107423745u,1107378689u,3254862337u,2986471937u,1644270081u,1644257793u,1644257793u,3523305985u,2718032385u,1644270081u,1644257793u,1711366657u,1644257793u,2717999617u,1644270081u,1644257793u,1644257793u,1644257793u,1644257793u,3254878721u,1107423745u,1107378689u,1107378689u,2986426881u,3523318273u,1644290561u,1644257793u,3523305985u,2718032385u,53761u,0u,0u,0u,65536u,49665u,0u,0u,0u,65536u,1107395073u,1174487553u,1107378689u,1107378689u,2986426881u,20993u,0u,0u,0u,1979777024u,53761u,0u,0u,0u,3791716352u,49665u,0u,0u,0u,4060151808u,1644270081u,1644257793u,1644257793u,3523305985u,1644290561u};
static const uint desertRows[40]={40u,4650u,4396u,4398u,48u,40u,4394u,4652u,4398u,48u,40u,4394u,4396u,4654u,48u,48u,4398u,5676u,5440u,852u,48u,4654u,5676u,5184u,852u,772u,5400u,5164u,5184u,852u,772u,5144u,5420u,5184u,852u,772u,5144u,5164u,5440u,852u};
static const uint jungleExits[40]={4653131u,5636206u,4653131u,3342386u,4653131u,3342386u,4653131u,2031671u,3342411u,5636206u,4653131u,2031671u,4653131u,5636206u,4325476u,5636206u,4653131u,5963856u,4325476u,5636206u,3932220u,2883690u,3932220u,5832760u,3932220u,5832760u,3276865u,3539000u,3276900u,2883690u,3932225u,3539000u,3932210u,2883610u,4915295u,7143465u,3932210u,7143465u,4915295u,3539055u};
#define NB 136
uint relkey(uint id){int2 d=(rect(id).xy-orig+1200)/40;return uint(d.x+64*d.y);}
void obstacle(int x,int y,int sx,int sy){
 LOOP for(int j=0;j<sy;j++)LOOP for(int i=0;i<sx;i++)working[(y+j)*10+x+i].x=0x200;
}
int2 kurastPreset(uint levelId,bool emitPins);
static bool probing;static int2 expectedMesaWP;void shuffledExit(){
 W=10;H=span.y/40;regionFlags=0;
 lowWord=game*0x6ac690c5u+666u+area;carryWord=666;rollCount=0;
 if(area==80||area==81){kurastPreset(area,true);return;}
 uint key=relkey(area-1)+(area==106?0:(relkey(area+1)<<12))+(area<<24);
 uint idx=NB;
 LOOP for(uint k=0;k<NB;k++)if(bkey[k]==key){idx=bval[k];break;}
 if(idx==NB)return;
 initFields();
 uint tag=layoutInfo[3*idx];regionFlags=(tag>>8)&255;
 LOOP for(uint k=0;k<(tag&255);k++)advanceRng();
 LOOP for(int y=0;y<H;y++){
  uint row=(layoutInfo[3*idx+((y+2)>>2)]>>(8*((y+2)&3)))&255;
  LOOP for(int x=0;x<10;x++){
   uint v=(rows10[row*5+x/2]>>(16*(x&1)))&65535;
   working[y*10+x].x=(v&4095)|((v>>12)<<20);
  }
 }
 if(area==41){
  if(orig.y<5000)obstacle(0,9,7,1);else obstacle(9,0,1,7);
  advanceRng();
 }else if(area!=106){
  uint row=advanceRng()&7,seen=0;
  LOOP for(uint j=0;j<5;j++){
   uint w=desertRows[row*5+j],d=(w>>8)&15;
   if(w>=4096 && !(seen&(1u<<d))){advanceRng();seen|=1u<<d;}
   obstacle((w&255)%10,(w&255)/10,d<=2||d==6?2:1,d>=3?2:1);
  }
 }
 LOOP for(uint j=0;j<3;j++)borderSubs(j==2?3:area==106?j+1:2-j);

 uint count=(H-2)*8;
 shuffleRooms(count);
 LOOP for(uint k=0;k<count;k++){
  uint p=working[121+k].x;int x=1+(p&7),y=1+(p>>3);
  if(!isFree(x,y))continue;
  uint f=(advanceRng()+1)&3;
  int2 d=area==43?int2(18,22):area==44?int2(15,30):area==106?((f&1)?int2(17,22):int2(12,17)):f<2?int2(31,26):f==2?int2(26,32):int2(21,32);
  if(area==106&&probing){
    expectedMesaWP=orig+40*int2(x,y)+((f&1)?int2(29,9):int2(34,34));
    return;
  }
  mark(area==41?55:area==42?56:area==43?62:area==44?65:107,40*int2(x,y)+d);
  break;
 }
}
static int gw;
int neighbor(int c,uint dir){return c+(dir==0?-gw:dir==1?gw:dir==2?1:-1);}
bool pathAt(int k){return lookup[k].w>0&&lookup[k].w<15;}
int jungleIdx(uint part,int i){return working[401+part].x+i%2+gw*(i/2);}
static const uint filesJ[18]={0,1,2,1,0,2,0,2,1,1,2,0,2,0,1,2,1,0};
static const uint clearing[16]={0,575,576,577,578,579,580,0,581,582,583,0,584,0,0,0};
void jungle(){
 int left=min(5000,min(rect(77).x,rect(78).x)),top=rect(78).y;
 int right=max(5000,max(rect(77).x,rect(78).x))+320;
 gw=(right-left)/160+2;
 int len=gw*((5000-top)/160+2);
 uint which=area==76?0:working[398].x;
 LOOP for(uint k=0;k<3;k++){
  int2 p=(int2(working[395+k].xy)-int2(left,top))/160+1;
  working[401+k].x=p.x+gw*p.y;
 }
 uint2 r=jungleState;
 bool done=false;
 LOOP for(uint trial=0;trial<12&&!done;trial++){
  LOOP for(int t=0;t<len;t++)lookup[t]=0;
  LOOP for(uint part=0;part<3;part++){
   uint side=part==0?(roll(r)&1):working[395+part].z&1;
   int start=working[401+part].x;int branches=0;
   LOOP for(uint count=0;count<16&&branches<2;count++){
    LOOP for(int j=0;j<12;j++)lookup[jungleIdx(part,j)]=uint4(part+1,0,0,0);
    int row=5;
    if(part){lookup[start+5*gw+side].z=1;lookup[start+5*gw+1-side].z=2;}
    LOOP for(uint child=1;child<=2;child++){
     if(working[395+child].w!=part)continue;
     uint d=working[395+child].z;
     lookup[start+gw*(d==0?0:d<=2?3:1)+((d==2||d==4)?1:0)].z=1;
    }
    branches=part!=0;int steps=0;
    int number=(part+1)*100;
    LOOP for(int h=0;h<14&&row>=0;h++){
     lookup[start+row*gw+side].y=number++;
     if(steps>0&&row>0){uint a=roll(r);if(a%3==0){steps=0;side^=1;continue;}}
     steps++;
     int beside=start+row*gw+1-side;
     if(steps>1&&beside/gw>1&&!lookup[beside].z){branches++;lookup[beside].z=2;}
     row--;
    }
   }
   LOOP for(uint tries=0;branches>3&&tries<8;tries++){
    int drop=roll(r)%branches;
    LOOP for(int j=0;j<12;j++){
     int pos=jungleIdx(part,j);
     if(lookup[pos].z==2){if(!drop){lookup[pos].z=0;break;}drop--;}
    }
    branches--;
   }
  }
  LOOP for(int k=gw;k<len-gw;k++){
   uint4 v=lookup[k];if(!v.x)continue;
   uint dir=0;
   if(v.z==1){
    uint best=10000;
    UNROLL for(uint j=0;j<4;j++){
     int u=neighbor(k,j);uint4 w=lookup[u];
     if(w.y&&w.y<best&&v.x==w.x){dir=8u>>j;best=w.y;}
    }
    UNROLL for(uint j=0;j<4;j++){
     int u=neighbor(k,j);
     if(dir&(8u>>j))lookup[u].w|=8u>>(j^1);
     if(lookup[u].z==1&&v.x!=lookup[u].x)dir|=8u>>j;
    }
   }
   if(v.y)UNROLL for(uint j=0;j<4;j++)if(abs(int(v.y)-int(lookup[neighbor(k,j)].y))==1)dir|=8u>>j;
   lookup[k].w|=dir;
  }
  done=true;
  LOOP for(int k=0;k<len;k++){
   uint start=roll(r)&3;
   if(lookup[k].z!=2)continue;
   uint own=lookup[k].x,v=lookup[k].w;bool empty=!v;
   LOOP for(uint j=0;j<4;j++){
    uint d=(j+start)&3;int u=neighbor(k,d);
    if(lookup[u].x==own&&pathAt(u)){v|=128u>>d;break;}
   }
   if(!v){done=false;break;}
   if(empty){
    bool none=true;
    LOOP for(uint j=0;j<4;j++){
     uint d=(j+start)&3;int u=neighbor(k,d);
     if(lookup[u].x!=own&&lookup[u].z==2){v|=128u>>d;none=false;break;}
    }
    uint chance=roll(r)&1,again=roll(r)&3;
    if(none&&chance)LOOP for(uint j=0;j<4;j++){
     uint d=(j+again)&3;if(pathAt(neighbor(k,d))&&!(v&(128u>>d))){v|=128u>>d;break;}
    }
   }
   UNROLL for(uint j=0;j<4;j++)if(v&(128u>>j))lookup[neighbor(k,j)].w|=128u>>(j^1);
   lookup[k].z=0;lookup[k].w|=v;
  }
 }
 if(!done)return;
 uint total=0;
 LOOP for(int j=0;j<12;j++){uint v=lookup[jungleIdx(which,j)].w;if(v>15&&!(v&15))total++;}
 uint2 random=levelRng(area);uint order=roll(random)%(total==3?6:2),idx=0;
 LOOP for(int j=0;j<12;j++){
  if(area==76?j>=10:j<2)continue;
  uint v=lookup[jungleIdx(which,j)].w;if(v<=15||(v&15))continue;
  uint code=(v>>4)&15;uint def=code<7?574+code:code<=10?573+code:584;if(!def||idx>=3)continue;
  uint permutation=order==0?36u:order==1?33u:order==2?24u:order==3?9u:order==4?18u:6u;uint f=(permutation>>(2*idx))&3;idx++;if(f==2)continue;
  int2 delta=0;uint item=(area==76?0:20)+(def-575)*2+f;
  if(item==0)delta=int2(75,71);
  if(item==1)delta=int2(110,86);
  if(item==2)delta=int2(75,71);
  if(item==3)delta=int2(50,51);
  if(item==4)delta=int2(75,71);
  if(item==5)delta=int2(50,51);
  if(item==6)delta=int2(75,71);
  if(item==7)delta=int2(55,31);
  if(item==8)delta=int2(75,51);
  if(item==9)delta=int2(110,86);
  if(item==10)delta=int2(75,71);
  if(item==11)delta=int2(55,31);
  if(item==12)delta=int2(75,71);
  if(item==13)delta=int2(110,86);
  if(item==14)delta=int2(100,66);
  if(item==15)delta=int2(110,86);
  if(item==16)delta=int2(75,71);
  if(item==17)delta=int2(80,91);
  if(item==18)delta=int2(100,66);
  if(item==19)delta=int2(110,86);
  if(item==20)delta=int2(60,60);
  if(item==21)delta=int2(106,44);
  if(item==22)delta=int2(60,60);
  if(item==23)delta=int2(56,89);
  if(item==24)delta=int2(60,60);
  if(item==25)delta=int2(56,89);
  if(item==26)delta=int2(65,50);
  if(item==27)delta=int2(56,54);
  if(item==28)delta=int2(100,50);
  if(item==29)delta=int2(106,44);
  if(item==30)delta=int2(65,60);
  if(item==31)delta=int2(56,54);
  if(item==32)delta=int2(50,60);
  if(item==33)delta=int2(26,44);
  if(item==34)delta=int2(95,75);
  if(item==35)delta=int2(41,109);
  if(item==36)delta=int2(50,60);
  if(item==37)delta=int2(41,109);
  if(item==38)delta=int2(95,75);
  if(item==39)delta=int2(111,54);
  int2 targetPoint=delta+160*int2(j%2,j/2);
  mark(area==76?84+f:86+2*f,targetPoint);
 }
}

// Work only on a cache miss. All units below are subtiles.
static uint fixKind;
static int2 landmark,kurastBase,riverPin;
static bool riverOnly;
bool fits(int2 p, int4 b){return inside(p,b.xy,b.zw);}
int2 snapBase(int2 xy,int2 base,int pitch){
 return base+int2(round(float2(xy-base)/float(pitch)))*pitch;
}
bool plausibleCity(int2 b){
 return b.x>=4320&&b.x<=5600&&b.y>=1800&&b.y<=3400;
}
#include "act4.hlsli"
#include "kurast.hlsli"
#include "alignment.hlsli"

void locateOther(uint act){
 uint start=act==2?40:act==3?75:act==4?103:109;
 uint end=act==2?74:act==3?102:act==4?108:136;
 LOOP for(uint k=start;k<=end;k++)setRect(k,unpack(aXY[k]),unpack(aWH[k]));
 layoutAct(act);
 if(!probing)calibrate(act);

 if(act==3&&kurastBase.x!=0){
   LOOP for(uint id=79;id<=83;id++){
    int4 b=rect(id);if(fits(person,b)){area=id;orig=b.xy;span=b.zw;return;}
   }
 }
 LOOP for(uint i=start;i<=end;i++){
  if(i==107)continue;
  int4 b=rect(i);
  if(inside(person,b.xy,b.zw)){area=i;orig=b.xy;span=b.zw;break;}
 }
 if(!area&&act==4&&inside(person,int2(6000,5600),int2(3600,2100)))area=107;
}
void otherActs(uint act){
 locateOther(act);
 if(!area||area==73||area==108||area>=131)return;
 if(area==50){uint2 state=levelRng(area);LOOP for(uint j=0;j<0;j++)roll(state);uint k=roll(state)%1;if(k==0){pin(40,5,43);pin(51,42,16);pin(51,44,82);}return;}
if(area==51){uint2 state=levelRng(area);LOOP for(uint j=0;j<0;j++)roll(state);uint k=roll(state)%1;if(k==0){pin(50,0,145);pin(50,144,0);pin(52,12,16);pin(52,144,142);}return;}
if(area==61){uint2 state=levelRng(area);LOOP for(uint j=0;j<0;j++)roll(state);uint k=roll(state)%1;if(k==0){pin(58,42,5);pin(150,43,50);}return;}
if(area==90){uint2 state=levelRng(area);LOOP for(uint j=0;j<0;j++)roll(state);uint k=roll(state)%6;if(k==1){pin(87,23,161);}if(k==2){pin(87,163,151);}if(k==4){pin(87,173,11);}if(k==0){pin(87,173,11);}if(k==5){pin(87,173,161);}if(k==3){pin(87,53,81);}return;}
if(area==91){uint2 state=levelRng(area);LOOP for(uint j=0;j<0;j++)roll(state);uint k=roll(state)%6;if(k==0){pin(89,48,56);pin(151,14,14);}if(k==5){pin(89,108,106);pin(151,14,179);}if(k==1){pin(89,168,156);pin(151,14,179);}if(k==3){pin(89,18,6);pin(151,184,179);}if(k==2){pin(89,28,166);pin(151,14,14);}if(k==4){pin(89,148,126);pin(151,97,97);}return;}
if(area==93){uint2 state=levelRng(area);LOOP for(uint j=0;j<0;j++)roll(state);uint k=roll(state)%1;if(k==0){pin(92,6,56);pin(152,42,12);}return;}
if(area==94){uint2 state=levelRng(area);LOOP for(uint j=0;j<0;j++)roll(state);uint k=roll(state)%3;if(k==2){pin(80,22,11);}if(k==0){pin(80,1,57);}if(k==1){pin(80,57,1);}return;}
if(area==95){uint2 state=levelRng(area);LOOP for(uint j=0;j<0;j++)roll(state);uint k=roll(state)%2;if(k==0){pin(80,57,11);}if(k==1){pin(80,57,21);}return;}
if(area==96){uint2 state=levelRng(area);LOOP for(uint j=0;j<0;j++)roll(state);uint k=roll(state)%2;if(k==1){pin(81,57,6);}if(k==0){pin(81,6,12);}return;}
if(area==97){uint2 state=levelRng(area);LOOP for(uint j=0;j<0;j++)roll(state);uint k=roll(state)%2;if(k==0){pin(81,62,96);}if(k==1){pin(81,1,62);}return;}
if(area==98){uint2 state=levelRng(area);LOOP for(uint j=0;j<0;j++)roll(state);uint k=roll(state)%2;if(k==1){pin(82,1,47);}if(k==0){pin(82,52,6);}return;}
if(area==99){uint2 state=levelRng(area);LOOP for(uint j=0;j<0;j++)roll(state);uint k=roll(state)%2;if(k==0){pin(82,67,6);}if(k==1){pin(82,52,1);}return;}
if(area==114){uint2 state=levelRng(area);LOOP for(uint j=0;j<2;j++)roll(state);uint k=roll(state)%4;if(k==1){pin(113,10,150);pin(153,171,57);}if(k==3){pin(113,290,86);pin(153,53,67);}if(k==2){pin(113,5,275);pin(153,50,58);}if(k==0){pin(113,100,11);pin(153,63,267);}return;}
if(area==116){uint2 state=levelRng(area);LOOP for(uint j=0;j<1;j++)roll(state);uint k=roll(state)%6;if(k==2){pin(115,25,21);}if(k==0){pin(115,130,1);}if(k==5){pin(115,25,16);}if(k==3){pin(115,45,145);}if(k==1){pin(115,75,91);}if(k==4){pin(115,5,135);}return;}
if(area==119){uint2 state=levelRng(area);LOOP for(uint j=0;j<1;j++)roll(state);uint k=roll(state)%6;if(k==2){pin(118,25,21);}if(k==0){pin(118,130,1);}if(k==3){pin(118,45,145);}if(k==5){pin(118,25,16);}if(k==1){pin(118,75,91);}if(k==4){pin(118,5,135);}return;}
if(area==120){uint2 state=levelRng(area);LOOP for(uint j=0;j<0;j++)roll(state);uint k=roll(state)%1;if(k==0){pin(118,57,126);pin(128,47,26);}return;}
if(area==121){uint2 state=levelRng(area);LOOP for(uint j=0;j<0;j++)roll(state);uint k=roll(state)%1;if(k==0){pin(122,57,30);}return;}
if(area==122){uint2 state=levelRng(area);LOOP for(uint j=0;j<4;j++)roll(state);uint k=roll(state)%3;if(k==1){pin(121,193,180);pin(123,258,368);}if(k==2){pin(121,193,180);pin(123,228,13);}if(k==0){pin(121,193,180);pin(123,68,333);}return;}
if(area==123){uint2 state=levelRng(area);LOOP for(uint j=0;j<4;j++)roll(state);uint k=roll(state)%3;if(k==2){pin(122,193,180);pin(124,228,13);}if(k==1){pin(122,193,180);pin(124,258,368);}if(k==0){pin(122,193,180);pin(124,68,333);}return;}
if(area==131){uint2 state=levelRng(area);LOOP for(uint j=0;j<0;j++)roll(state);uint k=roll(state)%1;if(k==0){pin(130,99,236);pin(132,90,5);}return;}
if(area==74){uint2 state=levelRng(area);LOOP for(uint j=0;j<62;j++)roll(state);uint k=roll(state)%4;if(k==1){pin(154,11,446);pin(54,427,426);}if(k==0){pin(154,431,861);pin(54,427,426);}if(k==3){pin(154,866,431);pin(54,427,426);}if(k==2){pin(154,431,11);pin(54,427,426);}return;}
if(area==124){uint2 state=levelRng(area);LOOP for(uint j=0;j<0;j++)roll(state);uint k=roll(state)%4;if(k==3){pin(155,20,205);pin(123,208,225);}if(k==0){pin(155,394,205);pin(123,208,225);}if(k==2){pin(155,206,391);pin(123,208,225);}if(k==1){pin(155,205,20);pin(123,208,225);}return;}
if(area==125){uint2 r=levelRng(area);uint2 c=newRoom(r);uint k=roll(c)&3;if(k==0)pin(156,140,459);if(k==2)pin(156,185,220);if(k==1)pin(156,174,174);if(k==3)pin(156,415,169);return;}
if(area==126){uint2 r=levelRng(area);uint2 c=newRoom(r);uint k=roll(c)&3;if(k==1)pin(156,174,174);if(k==0)pin(156,140,459);if(k==2)pin(156,185,220);if(k==3)pin(156,415,169);return;}
if(area==127){uint2 r=levelRng(area);uint2 c=newRoom(r);uint k=roll(c)&3;if(k==0)pin(156,140,459);if(k==2)pin(156,185,220);if(k==1)pin(156,174,174);if(k==3)pin(156,415,169);return;}
if(area==135){uint2 r=levelRng(area);uint2 c=newRoom(r);uint k=roll(c)&3;if(k==0)pin(156,140,459);if(k==1)pin(156,174,174);if(k==2)pin(156,185,220);if(k==3)pin(156,415,169);return;}
 uint a=area;
 if(a==40){gate(41);pin(47,218,180);pin(47,35,55);pin(50,50,142);return;}
 if(a>=41&&a<=45){gate(a-1);if(a<45)gate(a+1);if(a==45)pin(58,84,76);else shuffledExit();return;}
 if(a==46){
  int2 p=boss==66?int2(35,35):boss==67?int2(29,126):boss==68?int2(30,206):boss==69?int2(24,285):boss==70?int2(133,32):boss==71?int2(214,25):int2(295,32);
  mark(162,p);return;
 }
 if(a>=52&&a<=54){
  uint2 r=levelRng(a);LOOP for(uint j=0;j<4;j++)roll(r);
  LOOP for(uint k=0;k<4;k++){
   uint f=roll(r)&1;
   if(k==0)pin(a-1,0,(a==52?155:152)-5*f);
   if(k==1){if(a==54)pin(74,73,73);else pin(a+1,12,15);}
   if(k==2)pin(a-1,(a==52?149:147)-10*f,0);
   if(k==3&&a!=54){if(a==52)f=0;pin(a+1,132+10*f,135+10*f);}
   LOOP for(uint t=0;t<4;t++)roll(r);
  }return;
 }

 if(a>=75&&a<=83){
  if(a==75)gate(76);
  if(a>=76&&a<=78){if(a==76)gate(75);if(a==78)gate(79);LOOP for(uint i=76;i<=78;i++)if(a!=i)gate(i);}
  if(a>=79){gate(a-1);if(a!=83)gate(a+1);}
  if(a==76||a==78)jungle();if(a==80||a==81){pin(92,140,a==80?135:175);pin(92,260,a==80?135:175);shuffledExit();}
  if(a==82){pin(98,170,40);pin(99,65,35);}
  if(a==83){pin(100,155,85);pin(164,136,91);}
  return;
 }
 if(a==84||a==85){
  uint2 r=levelRng(a);LOOP for(uint j=0;j<4;j++)roll(r);
  LOOP for(uint k=0;k<4;k++){
   uint f=roll(r)%3;
   if(k==2)mark(76,int2(80,0)+unpack(getOffset(659,f)));
   if(k==3&&a==85)mark(165,int2(80,80)+unpack(getOffset(663,f)));
   LOOP for(uint t=0;t<4;t++)roll(r);
  }return;
 }
 if(a==102){pin(101,185,21);pin(166,40,65);pin(103,102,69);return;}
 if(a==106&&riverPin.x&&inside(riverPin,orig,span)){
   gate(105);
   mark(107,riverPin-orig);return;
 }
 if(a>=103&&a<=106){if(a!=103)gate(a-1);if(a!=106)gate(a+1);else shuffledExit();return;}

 if(a>=109&&a<=112){if(a!=109)gate(a-1);if(a!=112)gate(a+1);else if(span.x==320)pin(113,171,47);else pin(113,47,146);return;}
 if(a==117){if(span.x==800){pin(115,737,152);pin(118,52,146);}else{pin(115,152,742);pin(118,146,57);}return;}
 worldMaze();
}
