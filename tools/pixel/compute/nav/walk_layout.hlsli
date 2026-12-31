// Map never consumes the 82-word Full layout. In its place store a 32x24
// line coverage mask, 56 projected vertices and the set of active paths.
// Centre and corner projections use the same geometry with a fixed zoom.
float walkFraction(float2 a,float2 b,float2 limit){
 float2 v=b-a;
 float2 bounds=float2(v.x<0?-limit.x:limit.x,v.y<0?-limit.y:limit.y);
 float2 t=(bounds-a)/float2(v.x==0?1.:v.x,v.y==0?1.:v.y);
 return saturate(min(v.x==0?1.:t.x,v.y==0?1.:t.y));
}
void walkCover(float2 start,float2 end){
 // Conservative scan conversion of a thin segment. Expand by four map
 // units so that the edge still has antialiasing at fractional zoom.
 float2 a=start/float2(28.,22.)+float2(16.,12.);
 float2 b=end/float2(28.,22.)+float2(16.,12.);
 float2 lo=a.y<b.y?a:b,hi=a.y<b.y?b:a;
 float inv=rcp(max(.0001,hi.y-lo.y));
 int last=min(23,int(floor(hi.y+.28)));
 [loop]for(int y=max(0,int(floor(lo.y-.28)));y<=last;y++){
  float2 x=lerp(lo.xx,hi.xx,saturate((float(y)+float2(-.28,1.28)-lo.y)*inv));
  if(hi.y-lo.y<.0001)x=float2(a.x,b.x);
  uint left=uint(clamp(floor(min(x.x,x.y)-.22),0.,31.));
  uint right=uint(clamp(floor(max(x.x,x.y)+.22),0.,31.));
  InterlockedOr(packet[43u+y],(0xffffffffu<<left)&(0xffffffffu>>(31u-right)));
 }
}
// N8 contains a route prefix. Anchor the long segments at the logical
// position even when the smoothed player display crosses a wall corner.
uint projectChannels(uint lane,uint off,uint count,int2 hero,float2 fine){
 int2 player=unpack(packet[11])-unpack(packet[24]);
 bool compressed=(cells[859]&(1u<<lane))!=0u;
 int2 pos=localPassages()?localStart(player):(player/walkPitch)*walkPitch;
 uint n=0u,start=16u+56u*lane;
 float2 a=0.;
 float2 delta=float2(player-hero)-fine;
 if(any(abs(delta)>=.5)){
  a=float2(delta.x-delta.y,delta.x+delta.y)*float2(3.2,1.6);
  int2 pt=int2(round(a*16.));
  cells[start+n++]=(uint(pt.x)&65535u)|(uint(pt.y)<<16u);
  walkCover(float2(0.,0.),a);
 }
 // Crowded layouts can project the two neighbouring seam cells at
 // their exact shared boundary. Each half stays inside its own box.
 bool dense=compressed&&packet[23]-90u>=2u&&(packet[9]&0x3800u);
 uint size=compressed?count*2u:count;
 [loop]for(uint j=0u;j<size&&n<56u;j++){
  int2 halfStep=0;
  if(compressed){
   uint c=(cells[800u+off+(j>>1u)]>>((j&1u)*16u))&65535u;
   if(c==0x8080u)break;
   int2 incoming=int2(int(c<<24u)>>24,int(c<<16u)>>24);
   pos+=incoming;
   if(dense&&j+2u<size){
    uint t=j+1u;
    uint next=cells[800u+off+(t>>1u)]>>((t&1u)*16u);
    int2 d=int2(int(next<<24u)>>24,int(next<<16u)>>24);
    if(abs(d.x)+abs(d.y)==1&&any(pos/walkPitch!=(pos+d)/walkPitch)&&
       any(pos+d!=unpack(packet[28u+lane]))){
     // A bridge may turn along just one bank for several cells. Its
     // exact x or y must survive projection: rounding a seam midpoint
     // can put that entire leg on the impassable bank.
     bool safe=true;
     if(packet[23]-76u<3u){
      uint k=j+2u;
      uint q=cells[800u+off+(k>>1u)]>>((k&1u)*16u);
      int2 outgoing=int2(int(q<<24u)>>24,int(q<<16u)>>24);
      safe=dot(d,j?incoming:pos-player)>0&&dot(d,outgoing)>0;
     }
     if(safe){
      halfStep=d;
      pos+=d;
      j++;
     }
    }
   }
  }else pos=unpack(cells[800u+off+j]);
  float2 v=float2(pos-hero)-fine-.5*float2(halfStep);
  float2 b=float2(v.x-v.y,v.x+v.y)*float2(3.2,1.6);
  bool outside=any(abs(b)>float2(429.,254.));
  if(outside)b=lerp(a,b,walkFraction(a,b,float2(429.,254.)));
  int2 q=int2(round(b*16.));
  cells[start+n++]=(uint(q.x)&65535u)|(uint(q.y)<<16u);
  walkCover(a,b);
  if(outside)return n;
  a=b;
 }
 return n|(n<56u?(walkLength(lane)&128u):0u);
}
void publishWalkPaths(uint lane){
 if(lane>=8u)return;
 uint fraction=packet[13],mask=((packet[9]>>8)&255u)&~(fraction>>8u);
 uint count=walkLength(lane)&127u;
 cells[768u+lane]=0u;
 if(!lane)cells[0]=8u; // full checksum over this repurposed slice
 if(!count||!(mask&(1u<<lane)))return;
 uint off=0u;
 [loop]for(uint j=0;j<lane;j++)off+=walkLength(j)&127u;
 if(off+count>56u)return;
 int2 hero=unpack(packet[12])-unpack(packet[24]);
 float2 fine=float2(int(fraction<<28)>>28,int(fraction<<24)>>28)/16.;
 [branch]if(cells[859]!=0u){
  cells[768u+lane]=projectChannels(lane,off,count,hero,fine);
  return;
 }
 float2 a=0.;
 [loop]for(uint k=0;k<count;k++){
  float2 diff=float2(unpack(cells[800u+off+k])-hero)-fine;
  float2 b=float2(diff.x-diff.y,diff.x+diff.y)*float2(3.2,1.6);
  bool outside=any(abs(b)>float2(448.,264.));
  if(outside)b=lerp(a,b,walkFraction(a,b,float2(448.,264.)));
  int2 q=int2(round(b*16.));
  packet[67u+off+k]=(uint(q.x)&65535u)|(uint(q.y)<<16u);
  walkCover(a,b);
  if(outside)break;
  a=b;
 }
}
// For crowded rooms only: identical visible prefixes may use the same
// read-only vertex interval. Labels, endpoints and target IDs stay separate.
// Return zero unless the entire set fits, preserving fair allocation otherwise.
uint walkAliases(uint total){
 if(total<=56u)return 0u;
 uint aliases=0u;
 [loop]for(uint i=1u;i<6u;i++){
  uint n=cells[768u+i]&127u;
  if(!n)continue;
  [loop]for(uint k=0u;k<i;k++){
   if(cells[768u+i]!=cells[768u+k])continue;
   uint j=0u;
   [loop]for(;j<n;j++){
    if(cells[16u+i*56u+j]!=cells[16u+k*56u+j])break;
   }
   if(j==n){
    total-=n;
    aliases|=(k+1u)<<(i*3u);
    break;
   }
  }
 }
 return total<=56u?aliases:0u;
}
uint walkMarkers(Guide g,float2 limit,uint viewID){
 uint n=0,off=0;
 bool maze=cells[859]!=0u;
 uint stride=walkStride(g.valid),spare=56u,aliases=0u,starts=0u;
 [branch]if(maze){
  uint total=0u;
  [unroll]for(uint i=0u;i<8u;i++){
   uint count=cells[768u+i]&127u;
   spare-=min(stride,count);
   total+=count;
  }
  aliases=walkAliases(total);
 }
 [loop]for(uint s=0;s<8u;s++){
  uint len=maze?cells[768u+s]:walkLength(s),count=len&127u,start=off;
  if(maze&&!aliases&&count>stride){
   uint extra=min(count-stride,spare);
   spare-=extra;
   if(count>stride+extra){count=stride+extra;len=count;}
  }
  uint alias=(aliases>>(3u*s))&7u;
  if(alias)start=(starts>>(6u*(alias-1u)))&63u;
  else off+=count;
  if(aliases&&s<5u)starts|=start<<(6u*s);
  if(!(g.valid&(1u<<s))||!count||off>56u)continue;
  uint id=(packet[36u+(s>>2u)]>>((s&3u)*8u))&255u;
  float zoom=viewID==2u?.70:1.;
  float2 m=0.,lo=0.,hi=0.;
  bool complete=(len&128u)!=0u;
  [loop]for(uint j=0u;j<count;j++){
   uint p;
   [branch]if(maze){
    p=cells[16u+56u*s+j];
    // The corner map uses a subset of the centre map's visible prefix.
    // Both lanes read scratch, only one writes the shared vertex list.
    if(viewID==1u&&!alias)packet[67u+start+j]=p;
   }else p=packet[67u+start+j];
   float2 b=float2(int(p<<16)>>16,int(p)>>16)*(zoom/16.);
   bool edge=any(abs(b)>limit);
   m=edge?lerp(m,b,walkFraction(m,b,limit)):b;
   lo=min(lo,m);hi=max(hi,m);
   if(edge){count=j+1u;complete=false;break;}
  }
  bool approx=(g.approx&(1u<<s))!=0u;
  float2 v=float2(unpack(packet[28u+s])-g.hero)-g.fine;
  uint bits=id|(uint(approx)<<8)|(uint(isArrived(v,approx))<<9)|(uint(complete)<<10)|(count<<11)|(start<<17);
  uint2 bounds=uint2(int2(floor(lo))+1024)|(uint2(int2(ceil(hi))+1024)<<16);
  lookup[viewID*16u+n]=uint4(asuint(m),bounds);
  lookup[viewID*16u+8u+n]=uint4(0,0,0,bits);
  n++;
 }
 // Both views keep the same paths, even when clipping different prefixes.
 // Publish the dense record mask once, after dropping all empty paths.
 if(viewID==1u)packet[123]=(1u<<n)-1u;
 return n;
}
