#define NCITIES 17
#define NSAND 360
uint sandBlock(uint i){return lookup[0+(i>>2)][i&3];}
uint sandSelector(uint i){return lookup[16+(i>>2)][i&3];}
uint sandCoords(uint i){return lookup[23+(i>>2)][i&3];}
uint sandEnd(uint i){return lookup[113+(i>>2)][i&3];}
// Selector bit 9 chooses the orientation. Each 8-selector block has
// one local base row and eight three-bit offsets, in original row order.
uint desertRow(uint k){
 uint sel=(sandSelector(k/5u/8u)>>(6*((k>>3)%5)))&63;
 uint v=sandBlock(sel);
 return (k>>9)*180+(v&255)+((v>>(8+3*(k&7)))&7);
}
void loadAtlas2(){
 lookup[0]=uint4(0xb6c68800u,0xb1b48806u,0x234480cu,0xb6c68811u);
 lookup[1]=uint4(0x2344817u,0x8db4881cu,0xb6c68821u,0xb1b48827u);
 lookup[2]=uint4(0xb6c6882du,0xb1b48833u,0xb6c68839u,0x1634483fu);
 lookup[3]=uint4(0xb6c68845u,0x1634484bu,0x8d120051u,0xd120056u);
 lookup[4]=uint4(0xb6c6885au,0x8db48860u,0x16344865u,0xb6c6886bu);
 lookup[5]=uint4(0x16344871u,0x6db48877u,0x46887bu,0x16344880u);
 lookup[6]=uint4(0x468886u,0x1634488bu,0xb1a44091u,0x8d120097u);
 lookup[7]=uint4(0x1634489cu,0x163448a2u,0xb1a440a8u,0xb1a440aeu);
 lookup[8]=uint4(0x468800u,0x16344805u,0xb6c6880bu,0x16344811u);
 lookup[9]=uint4(0x8d120017u,0x8d12001cu,0x16344827u,0x16344833u);
 lookup[10]=uint4(0x344839u,0x1634483du,0x468843u,0x16344848u);
 lookup[11]=uint4(0xb1a4404eu,0xb1a44054u,0x6892405au,0x1634485eu);
 lookup[12]=uint4(0x16344864u,0xb1a4406au,0xb1a44070u,0x8d248876u);
 lookup[13]=uint4(0x8d24887bu,0x11a20080u,0x11a20085u,0xb1a4408au);
 lookup[14]=uint4(0xb1a44090u,0xb1b48896u,0xb1b4889cu,0xb1a440a2u);
 lookup[15]=uint4(0xb1b488aeu,0x0u,0x0u,0x0u);
 lookup[16]=uint4(0x40c2040u,0x7185145u,0x9249208u,0xc2cb289u);
 lookup[17]=uint4(0x1028f38du,0x15513491u,0x175d6555u,0x166da658u);
 lookup[18]=uint4(0x1d75c71cu,0x101c7deu,0x51440c2u,0x3081005u);
 lookup[19]=uint4(0x20145144u,0x248e2861u,0x21860825u,0x209648e2u);
 lookup[20]=uint4(0x238a1860u,0x261a0964u,0x61a7226u,0x2aa69a06u);
 lookup[21]=uint4(0x2ea2db2bu,0x31c30beeu,0x35d34cf2u,0x39e37db6u);
 lookup[22]=uint4(0x3befbebau,0x3c7bbu,0x0u,0x0u);
 lookup[23]=uint4(0x231b24f2u,0x233324f2u,0x1b1324f2u,0x211324f2u);
 lookup[24]=uint4(0x191b24f2u,0x213b24f2u,0x23332af2u,0x234b2af2u);
 lookup[25]=uint4(0x212b2af2u,0x194b2af2u,0x1b532af2u,0x21532af2u);
 lookup[26]=uint4(0x1b1222f2u,0x130a22f2u,0x190a22f2u,0x111222f2u);
 lookup[27]=uint4(0x112a22f2u,0x2112e2f2u,0x212ae2f2u,0x190ae2f2u);
 lookup[28]=uint4(0x1f0ae2f2u,0x1712e2f2u,0x1f32e2f2u,0x1919e4f2u);
 lookup[29]=uint4(0x1111e4f2u,0x1711e4f2u,0xf19e4f2u,0xf31e4f2u);
 lookup[30]=uint4(0x213aecf2u,0x2152ecf2u,0x1f32ecf2u,0x195aecf2u);
 lookup[31]=uint4(0x1f5aecf2u,0x23332af8u,0x234b2af8u,0x1b2b2af8u);
 lookup[32]=uint4(0x212b2af8u,0x19332af8u,0x21532af8u,0x234b30f8u);
 lookup[33]=uint4(0x236330f8u,0x214330f8u,0x196330f8u,0x1b6b30f8u);
 lookup[34]=uint4(0x216b30f8u,0x212ae8f8u,0x2142e8f8u,0x1922e8f8u);
 lookup[35]=uint4(0x1f22e8f8u,0x172ae8f8u,0x1f4ae8f8u,0x2152f2f8u);
 lookup[36]=uint4(0x216af2f8u,0x1f4af2f8u,0x176af2f8u,0x1972f2f8u);
 lookup[37]=uint4(0x1f72f2f8u,0x1b122270u,0x1b2a2270u,0x130a2270u);
 lookup[38]=uint4(0x190a2270u,0x11122270u,0x19322270u,0x13092070u);
 lookup[39]=uint4(0xb012070u,0x11012070u,0x9092070u,0x9212070u);
 lookup[40]=uint4(0xb292070u,0x1909e070u,0x1921e070u,0x1101e070u);
 lookup[41]=uint4(0x1701e070u,0xf09e070u,0x1729e070u,0x1110e270u);
 lookup[42]=uint4(0x908e270u,0xf08e270u,0x710e270u,0x728e270u);
 lookup[43]=uint4(0x930e270u,0x920e870u,0x728e870u,0x740e870u);
 lookup[44]=uint4(0x948e870u,0xf48e870u,0xb292a70u,0x9312a70u);
 lookup[45]=uint4(0x9492a70u,0xb512a70u,0x2112e2d0u,0x212ae2d0u);
 lookup[46]=uint4(0x190ae2d0u,0x1f0ae2d0u,0x1712e2d0u,0x1f32e2d0u);
 lookup[47]=uint4(0x212ae8d0u,0x2142e8d0u,0x1f22e8d0u,0x194ae8d0u);
 lookup[48]=uint4(0x1f4ae8d0u,0x1909e0d0u,0x1101e0d0u,0x1701e0d0u);
 lookup[49]=uint4(0xf09e0d0u,0xf21e0d0u,0x1129e0d0u,0x1f0aa0d0u);
 lookup[50]=uint4(0x1f22a0d0u,0x1702a0d0u,0x1d02a0d0u,0x150aa0d0u);
 lookup[51]=uint4(0x1d2aa0d0u,0x1711a2d0u,0xf09a2d0u,0x1509a2d0u);
 lookup[52]=uint4(0xd11a2d0u,0xd29a2d0u,0xf31a2d0u,0x1f32aad0u);
 lookup[53]=uint4(0x1f4aaad0u,0x1d2aaad0u,0x1d52aad0u,0x1919e452u);
 lookup[54]=uint4(0x1931e452u,0x1111e452u,0x1711e452u,0xf19e452u);
 lookup[55]=uint4(0x1110e252u,0x908e252u,0xf08e252u,0x710e252u);
 lookup[56]=uint4(0x728e252u,0x930e252u,0x1711a252u,0x1729a252u);
 lookup[57]=uint4(0xf09a252u,0x1509a252u,0xd11a252u,0xf18a452u);
 lookup[58]=uint4(0x710a452u,0xd10a452u,0x518a452u,0x530a452u);
 lookup[59]=uint4(0x738a452u,0xf48aa52u,0x728aa52u,0x530aa52u);
 lookup[60]=uint4(0x548aa52u,0x750aa52u,0xd50aa52u,0x930ec52u);
 lookup[61]=uint4(0x738ec52u,0x750ec52u,0x958ec52u,0xf58ec52u);
 lookup[62]=uint4(0x1128e858u,0x920e858u,0xf20e858u,0x728e858u);
 lookup[63]=uint4(0x740e858u,0x948e858u,0xf30aa58u,0x728aa58u);
 lookup[64]=uint4(0xd28aa58u,0x530aa58u,0x548aa58u,0x750aa58u);
 lookup[65]=uint4(0xf60b058u,0x740b058u,0x548b058u,0x560b058u);
 lookup[66]=uint4(0x768b058u,0xd68b058u,0x1168f258u,0x948f258u);
 lookup[67]=uint4(0x750f258u,0x768f258u,0x970f258u,0xf70f258u);
 lookup[68]=uint4(0x16258725u,0x163d8725u,0xe1d8725u,0x141d8725u);
 lookup[69]=uint4(0xc258725u,0xe1c8525u,0x6148525u,0xc148525u);
 lookup[70]=uint4(0x41c8525u,0x4348525u,0x63c8525u,0x141d4525u);
 lookup[71]=uint4(0x14354525u,0xc154525u,0x12154525u,0xa1d4525u);
 lookup[72]=uint4(0x123d4525u,0xc244725u,0x41c4725u,0xa1c4725u);
 lookup[73]=uint4(0x2244725u,0x23c4725u,0x4444725u,0x4344d25u);
 lookup[74]=uint4(0x23c4d25u,0x2544d25u,0x45c4d25u,0xa5c4d25u);
 lookup[75]=uint4(0x63c8f25u,0x4448f25u,0x45c8f25u,0x6648f25u);
 lookup[76]=uint4(0xc648f25u,0x1c264785u,0x1c3e4785u,0x141e4785u);
 lookup[77]=uint4(0x1a1e4785u,0x12264785u,0x1a464785u,0x141d4585u);
 lookup[78]=uint4(0xc154585u,0x12154585u,0xa1d4585u,0xa354585u);
 lookup[79]=uint4(0xc3d4585u,0x1a1e0585u,0x1a360585u,0x12160585u);
 lookup[80]=uint4(0x18160585u,0x101e0585u,0x183e0585u,0x12250785u);
 lookup[81]=uint4(0xa1d0785u,0x101d0785u,0x8250785u,0x83d0785u);
 lookup[82]=uint4(0xa450785u,0x142d4907u,0xc254907u,0x12254907u);
 lookup[83]=uint4(0xa2d4907u,0xc244707u,0x41c4707u,0xa1c4707u);
 lookup[84]=uint4(0x2244707u,0x23c4707u,0x4444707u,0x12250707u);
 lookup[85]=uint4(0x123d0707u,0xa1d0707u,0x101d0707u,0x8250707u);
 lookup[86]=uint4(0xa2c0907u,0x2240907u,0x8240907u,0x2c0907u);
 lookup[87]=uint4(0x440907u,0x24c0907u,0xa5c0f07u,0x23c0f07u);
 lookup[88]=uint4(0x440f07u,0x5c0f07u,0x2640f07u,0x8640f07u);
 lookup[89]=uint4(0xc645107u,0x4445107u,0x24c5107u,0x2645107u);
 lookup[90]=uint4(0x46c5107u,0xa6c5107u,0x1475550du,0xa75550du);
 lookup[91]=uint4(0xc7d550du,0x127d550du,0xc3c4d0du,0x4344d0du);
 lookup[92]=uint4(0xa344d0du,0x23c4d0du,0x2544d0du,0x45c4d0du);
 lookup[93]=uint4(0xa440f0du,0x23c0f0du,0x83c0f0du,0x440f0du);
 lookup[94]=uint4(0x5c0f0du,0x2640f0du,0xa74150du,0x254150du);
 lookup[95]=uint4(0x5c150du,0x74150du,0x27c150du,0x87c150du);
 lookup[96]=uint4(0xc7c570du,0x45c570du,0x264570du,0x27c570du);
 lookup[97]=uint4(0x484570du,0xa84570du,0x1265170du,0x127d170du);
 lookup[98]=uint4(0x87d170du,0xa85170du,0x1085170du,0x1665972fu);
 lookup[99]=uint4(0x167d972fu,0xc7d972fu,0xe85972fu,0x1485972fu);
 lookup[100]=uint4(0x63c8f2fu,0xc3c8f2fu,0x4448f2fu,0x45c8f2fu);
 lookup[101]=uint4(0x6648f2fu,0x444512fu,0xa44512fu,0x24c512fu);
 lookup[102]=uint4(0x264512fu,0x46c512fu,0xc7c572fu,0x45c572fu);
 lookup[103]=uint4(0x264572fu,0x27c572fu,0x484572fu,0xa84572fu);
 lookup[104]=uint4(0xe84992fu,0x664992fu,0x46c992fu,0x484992fu);
 lookup[105]=uint4(0x68c992fu,0xc8c992fu,0x146d592fu,0x1485592fu);
 lookup[106]=uint4(0x1265592fu,0xa85592fu,0xc8d592fu,0x128d592fu);
 lookup[107]=uint4(0x1c66578fu,0x1c7e578fu,0x1a5e578fu,0x127e578fu);
 lookup[108]=uint4(0x1486578fu,0x1a86578fu,0x127d178fu,0xa5d178fu);
 lookup[109]=uint4(0x865178fu,0x87d178fu,0xa85178fu,0x1085178fu);
 lookup[110]=uint4(0x1485598fu,0xc65598fu,0xa6d598fu,0xa85598fu);
 lookup[111]=uint4(0xc8d598fu,0x128d598fu,0x1a6e198fu,0x1a86198fu);
 lookup[112]=uint4(0x1866198fu,0x1086198fu,0x128e198fu,0x188e198fu);
 lookup[113]=uint4(0x24e4f4e4u,0xf4e4e824u,0xe8e4ff24u,0xe424e4e4u);
 lookup[114]=uint4(0xe4f4e4e5u,0x24fce424u,0xe5e424e4u,0xf404f4e4u);
 lookup[115]=uint4(0xe4f4e4e8u,0xe4e82424u,0xe4ea24f4u,0xe4f4e4e8u);
 lookup[116]=uint4(0xe4fc2424u,0xe4e504f4u,0xe4f4e4e8u,0xe4e82424u);
 lookup[117]=uint4(0xe5e424e4u,0xe4f4e4e5u,0x2400e424u,0xe5e424e4u);
 lookup[118]=uint4(0xe5e4e4e4u,0xe4e5eae4u,0xf4e4e4e5u,0xe82424e4u);
 lookup[119]=uint4(0xf424f4e4u,0x24e4e4e8u,0xe4e5e5e4u,0xe424e4f4u);
 lookup[120]=uint4(0x24e424fcu,0xe4e4e5e4u,0xe4e804f4u,0x2424e4f4u);
 lookup[121]=uint4(0xe424e4e4u,0x4e4e5e5u,0x24e424e4u,0xe5e424e4u);
 lookup[122]=uint4(0xe4e4ffe4u,0xe5e8e4e5u,0xeae4e5e4u,0xe424e4e4u);
 lookup[123]=uint4(0xe424e5e5u,0xe4e5e424u,0xe5e4e4fcu,0xe5f4e8e4u);
 lookup[124]=uint4(0xe8e4e5e4u,0x24e404e4u,0x24e4e424u,0xe4e5e5e4u);
 lookup[125]=uint4(0xe424e4f4u,0x24e42400u,0xe4e4e5e4u,0xeae4e5e4u);
 lookup[126]=uint4(0xe4e5e4e5u,0xe4f4e4e8u,0xe4e82424u,0xe5e424e4u);
 lookup[127]=uint4(0xe4f4e4e5u,0x24fce424u,0xe5e424e4u,0x24e4e4e4u);
 lookup[128]=uint4(0x24e4e424u,0xe4e5e5e4u,0xe424e404u,0xe424e424u);
 lookup[129]=uint4(0xe4ffe4e5u,0xe8e4e5e4u,0xe5e4e5f4u,0xeaf4e8e4u);
 lookup[130]=uint4(0xe4e4e8e4u,0xe5e5e424u,0xe424e424u,0xe4fce4e5u);
 lookup[131]=uint4(0xe8e4e5e4u,0xe5e4e5f4u,0xf4e8e8e4u,0xe8e8e4e5u);
 lookup[132]=uint4(0xe8e4eaf4u,0xe5e424e4u,0xe424e4e5u,0xe4fce4e5u);
 lookup[133]=uint4(0xe8e4e5e4u,0xe5e4e5f4u,0xf4e4e8e4u,0xe8e4e500u);
 lookup[134]=uint4(0xea24f4e4u,0xe5fce8e4u,0xe8e4e5e4u,0xe5e4e5f4u);
 lookup[135]=uint4(0xf4e4e8e4u,0xe8e4e504u,0x0u,0x0u);
}
uint fetch_trees(uint i){return lookup[0+(i>>2)][i&3];}
uint fetch_cities(uint i){return lookup[13+(i>>2)][i&3];}
void loadAtlas3(){
 lookup[0]=uint4(0u,1567968637u,1569017213u,1433750909u);
 lookup[1]=uint4(1434799485u,897404285u,1165315453u,1166364029u);
 lookup[2]=uint4(1031097725u,1032146301u,1300061557u,0u);
 lookup[3]=uint4(1569021301u,0u,1434803573u,1165319541u);
 lookup[4]=uint4(1433230709u,0u,1299012981u,1300061557u);
 lookup[5]=uint4(1300061573u,1567972741u,0u,1433755013u);
 lookup[6]=uint4(0u,1166368133u,0u,1435327877u);
 lookup[7]=uint4(1300061573u,1301110149u,1300059509u,0u);
 lookup[8]=uint4(1569019253u,0u,1434801525u,1031099765u);
 lookup[9]=uint4(1299010933u,1300059509u,1164793205u,1165841781u);
 lookup[10]=uint4(1300059525u,1567970693u,0u,1433752965u);
 lookup[11]=uint4(0u,1032148357u,1300059525u,1301108101u);
 lookup[12]=uint4(1165841797u,1166890373u,0u,0u);
 lookup[13]=uint4(15724u,17772u,19820u,13684u);
 lookup[14]=uint4(15732u,19828u,21876u,11644u);
 lookup[15]=uint4(15740u,17788u,13700u,15748u);
 lookup[16]=uint4(19844u,21892u,15756u,17804u);
 lookup[17]=uint4(19852u,0u,0u,0u);
}
uint fetch_hellXY(uint i){return lookup[0+(i>>2)][i&3];}
void loadAtlas4(){
 lookup[0]=uint4(31873u,33919u,36477u,31873u);
 lookup[1]=uint4(33919u,33397u,31873u,33919u);
 lookup[2]=uint4(34951u,31873u,33919u,34951u);
 lookup[3]=uint4(31873u,29317u,28795u,31873u);
 lookup[4]=uint4(29317u,28795u,31873u,29317u);
 lookup[5]=uint4(27269u,31873u,29317u,30349u);
 lookup[6]=uint4(31873u,29317u,28795u,31873u);
 lookup[7]=uint4(29317u,28795u,31873u,29317u);
 lookup[8]=uint4(27269u,31873u,29317u,30349u);
 lookup[9]=uint4(31873u,31883u,34441u,31873u);
 lookup[10]=uint4(31883u,29835u,31873u,31883u);
 lookup[11]=uint4(29835u,31873u,31883u,32915u);
 lookup[12]=uint4(31105u,33151u,35709u,31105u);
 lookup[13]=uint4(33151u,34183u,31105u,33151u);
 lookup[14]=uint4(34183u,31105u,33151u,34183u);
 lookup[15]=uint4(31105u,28549u,28027u,31105u);
 lookup[16]=uint4(28549u,28027u,31105u,28549u);
 lookup[17]=uint4(26501u,31105u,28549u,29581u);
 lookup[18]=uint4(31105u,28549u,28027u,31105u);
 lookup[19]=uint4(28549u,28027u,31105u,28549u);
 lookup[20]=uint4(26501u,31105u,28549u,29581u);
 lookup[21]=uint4(31105u,31115u,33673u,31105u);
 lookup[22]=uint4(31115u,29067u,31105u,31115u);
 lookup[23]=uint4(29067u,31105u,31115u,32147u);
}
uint fetch_iceXY(uint i){return lookup[0+(i>>2)][i&3];}
void loadAtlas5(){
 lookup[0]=uint4(27991u,22871u,60922u,96587u);
 lookup[1]=uint4(27971u,126458u,27991u,91467u);
 lookup[2]=uint4(60922u,96587u,96567u,126458u);
}
