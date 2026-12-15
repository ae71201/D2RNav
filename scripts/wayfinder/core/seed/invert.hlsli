#include "plane.hlsli"
static int gridDelta=0;
// The sampling grid is centered on the selected town anchor.
groupshared uint cells[961],bad,face,stage,anchor,stHash,chosen,maximum,found,failed;
groupshared uint primaryCount,extraCount;

uint pairKey(uint2 v){return v.x|(v.y<<16);}
uint2 unpackKey(uint v){return uint2(v&65535,v>>16);}
uint zone(uint f){return f<4?1u:f==4?40u:f==5?75u:f==6?103u:109u;}
uint roomSeed(uint g,uint k,uint f){
    uint2 s=uint2(g*marshMul+666u+zone(f),666);
    [loop]for(uint j=0;j<k;j++)s=next64(s);
    return s.x*marshMul+666;
}
bool guardAt(uint game,uint f,uint step){
    uint root=roomSeed(game,step,f);
    uint start=0,size=guardSize(f);
    [loop]for(uint j=0;j<guardCount(f);j++){
        uint2 s=uint2(root,666);uint tick=0;bool ok=true;
        [loop]for(uint i=0;i<size;i++){
            uint tag=getguardWords(start+size*j+i);
            uint v=cells[int(tag&1023)+gridDelta]; if(!v)continue;
            [loop]while(tick<((tag>>10)&255)){s=next64(s);tick++;}
            if((f<4?s.x%12+1:(tag>>18)-s.x%max(1u,tag>>18))!=v){ok=false;break;}
        }
        if(ok)return true;
    }
    return false;
}

bool guardPass(uint game,uint f){return guardAt(game,f,guardTick(f));}
bool confirmGame(uint g,uint f){
    uint root=roomSeed(g,primaryTick(f),f);
    [loop]for(uint j=0;j<modelCount(f);j++){
        uint base=6*j,start=ruleAt(base+2),size=ruleAt(base+3),tick=0;
        uint2 s=uint2(root,666);bool match=true;
        [loop]for(uint i=0;i<size;i++){
            uint tag=getroomWords(start+i),v=cells[int(tag&1023)+gridDelta];if(!v)continue;
            [loop]while(tick<((tag>>10)&255)){s=next64(s);tick++;}
            if((f<4?s.x%12+1:(tag>>18)-s.x%max(1u,tag>>18))!=v){match=false;break;}
        }
        if(match)return guardPass(g,f);
    }
    return false;
}
void checkRoot(uint root,uint start,uint size,uint f){
    uint2 s=uint2(root,666);uint tick=0;
    [loop]for(uint i=0;i<size;i++){
        uint tag=getroomWords(start+i),v=cells[int(tag&1023)+gridDelta];if(!v)continue;
        [loop]while(tick<((tag>>10)&255)){s=next64(s);tick++;}
        if((f<4?s.x%12+1:(tag>>18)-s.x%max(1u,tag>>18))!=v)return;
    }

    // Only a complete two-room observation permits alternate room ticks.
    bool full=f>=6&&primaryCount==size&&extraCount==guardSize(f);
    [loop]for(int shift=full?-2:0;shift<=(full?2:0);shift++){
        uint k=primaryTick(f)+shift;
        Plane p=planeAt(k,(root-666u)*0x8a3e6e0du);
        [loop]for(uint a=0;a<p.width;a++){
            uint2 xx=p.firstX,yy=p.firstY;
            p.firstX=wideAdd(p.firstX,p.colX);
            p.firstY=wideAdd(p.firstY,p.colY);
            [loop]for(uint b=0;b<p.height;b++){
                bool fits=(xx.y|yy.y)==0 && yy.x<marshMul;
                uint g=(xx.x-667u)*0x8a3e6e0du;
                xx=wideAdd(xx,p.rowX);
                yy=wideAdd(yy,p.rowY);
                if(!fits)continue;
                g-=(zone(f)-1)*0x8a3e6e0du;
                if(roomSeed(g,k,f)!=root)continue;
                bool valid=false;
                // Test the primary tick first, then -2, -1, +1, +2
                // only for a complete two-room observation.
                [loop]for(int d=0;d<=(full?4:0);d++){
                    if(guardAt(g,f,guardTick(f)+(d==0?0:d<=2?d-3:d-2))){valid=true;break;}
                }
                if(!valid)continue;
                InterlockedMin(chosen,g);InterlockedMax(maximum,g);InterlockedOr(found,1);
            }
        }
    }
}
float coeffAt(uint baseAt,uint idx,float scale){
    uint w=matrixAt(baseAt+(idx>>1));
    return float(int(w<<((idx&1)?0:16))>>16)*scale;
}
// Four packed QR coefficients per dot. The unused lanes in a tail are
// zero, including the last short block of a row.
float rowDot(uint base, uint index, float4 x){
    uint i=base+(index>>1);
    uint2 w=uint2(matrixAt(i),matrixAt(i+1));
    if(index&1)w=(w>>16)|(uint2(w.y,matrixAt(i+2))<<16);
    int4 q=int4(w.x<<16,w.x,w.y<<16,w.y)>>16;
    return dot(float4(q),x);
}
void invert(uint model,uint f,uint guess,uint share,uint task){
    uint at=6*model;
    uint off=ruleAt(at),n=ruleAt(at+1),src=ruleAt(at+2),size=ruleAt(at+3);
    uint Q=off+n,R=Q+((n*n+1)>>1);
    float target[18],z[18],budget[19];
    int coef[18],upper[18];
    // Shift observations in from the high row down to row zero. A dynamic
    // private array here made RDNA reserve a scratch stack for every thread.
    // Preserve the ascending dot-product order and the final 0.5 component.
    float4 u0=float4(.5,0,0,0),u1=0,u2=0,u3=0,u4=0;
    uint carry=0;
    [loop]for(int ii=int(n)-2;ii>=0;--ii){
        uint refTag=getroomWords(src+size+uint(ii)),code=cells[refTag?int(refTag&1023)+gridDelta:0];
        uint value;
        if(f>=4){
            uint modN=(refTag>>10)&31;
            if(!modN)carry=0;
            else{
             if(!code){code=1+(guess-1)%modN;guess=1+(guess-1)/modN;}
             if(!code||code>modN)return;
             carry=(2*modN-code+carry*((refTag>>15)&31)-(refTag>>20))%modN;
            }
            value=carry;
        }else{
            if(!code)code=guess;
            if(code>12)return;
            uint r=(code-1)&3;
            carry=(carry+code-1)%3;
            r+=4*((carry+3-r)%3);
            if(refTag&4096)carry=0;
            value=r;
        }
        float obs=float(value)+.5-asfloat(getroomWords(src+size+n-1+ii));
        u4=float4(u3.w,u4.xyz);u3=float4(u2.w,u3.xyz);
        u2=float4(u1.w,u2.xyz);u1=float4(u0.w,u1.xyz);
        u0=float4(obs,u0.xyz);
    }
    [loop]for(uint i=0;i<n;i++){
        float sum=0;
        float4 a0=u0,a1=u1,a2=u2,a3=u3,a4=u4;
        [loop]for(uint k=0;k<n;k++){
            sum+=coeffAt(Q,i*n+k,1.0/32767)*a0.x;
            a0=float4(a0.yzw,a1.x);a1=float4(a1.yzw,a2.x);
            a2=float4(a2.yzw,a3.x);a3=float4(a3.yzw,a4.x);
            a4=float4(a4.yzw,0);
        }
        target[i]=sum;
    }
    // Maintain QR coordinates in registers, nearest row first.
    float4 a=0,b=0,c=0,d=0;
    uint paths[19],partial[19];partial[n]=0;
    paths[n]=((share<<8)-1)<<16;
    int row=int(n)-1;budget[n]=float(n)*.25+.002;bool enter=true;
    // Bound all branches to avoid stalling the renderer on bad input.
    [loop]for(uint iter=0;iter<80000;iter++){
        if(row>=int(n))return;
        uint baseR=uint(row)*n-(uint(row)*uint(row+1))/2;
        float diag=coeffAt(R,baseR+row,1.0/4096);
        if(enter){
            float mid=target[row];
            uint offset=baseR+row+1;
            uint count=n-1-row;
            float sum=rowDot(R,offset,a)+rowDot(R,offset+4,b);
            if(count>8)sum+=rowDot(R,offset+8,c);
            if(count>12)sum+=rowDot(R,offset+12,d);
            mid-=sum*(1.0/4096);
            mid/=diag;z[row]=mid;
            float w=sqrt(max(0,budget[row+1]))/abs(diag)+.00003;
            coef[row]=int(ceil(mid-w));upper[row]=int(floor(mid+w));
        }else coef[row]++;
        if(coef[row]>upper[row]){
            a=float4(a.yzw,b.x);b=float4(b.yzw,c.x);
            c=float4(c.yzw,d.x);d=float4(d.yzw,0);
            row++;enter=false;continue;
        }
        // Each model worker owns 256 integer slots. High nodes may span
        // several workers. Below row 6, a single midpoint owner walks the
        // entire subtree. A tiny or zero weight still has one integer slot.
        [branch]if(share>1&&row>=6){
            uint interval=paths[row+1], first=interval&65535, last=interval>>16;
            [branch]if((first>>8)!=(last>>8)){
                float mid=z[row], limit=budget[row+1];
                float radius=sqrt(max(0,limit))/abs(diag)+.00003;
                int lower=int(ceil(mid-radius));
                precise float total=0, below=0, through=0;
                [loop]for(int x=lower;x<=upper[row];x++){
                    float dx=(float(x)-mid)*diag;
                    float e=max(0,limit-dx*dx);
                    float w=e*e;w*=w;
                    if(x==coef[row])below=total;
                    total+=w;
                    if(x==coef[row])through=total;
                }
                if(total>0){
                    uint count=last-first+1;
                    uint lowerCut=min(count-1,uint(round(count*(below/total))));
                    uint upperCut=min(count,uint(round(count*(through/total))));
                    last=first+max(lowerCut+1,upperCut)-1;
                    first+=lowerCut;
                }
                if(task<(first>>8)||task>(last>>8)){enter=false;continue;}
            }
            if(row==6&&task!=((first+last)>>9)){enter=false;continue;}
            paths[row]=first|(last<<16);
        }
        uint root=partial[row+1]+matrixAt(off+row)*uint(coef[row]);
        if(!row){
            checkRoot(root,src,size,f);enter=false;
        }else{
            d=float4(c.w,d.xyz);c=float4(b.w,c.xyz);
            b=float4(a.w,b.xyz);a=float4(coef[row],a.xyz);
            partial[row]=root;
            float dist=(float(coef[row])-z[row])*diag;
            budget[row]=budget[row+1]-dist*dist;row--;enter=true;
        }
    }
    InterlockedOr(failed,1);
}
void searchCamp(uint model,uint f,uint share,uint task){
    uint at=6*model;
    uint base=ruleAt(at+2)+ruleAt(at+3),limit=1,missing=0;
    [loop]for(uint k=0;k<ruleAt(at+4);k++){
        uint item=getroomWords(base+k);
        if(item) if(!cells[int(item&1023)+gridDelta]){missing++;limit*=f>=4?((item>>10)&31):12;}
    }
    if(missing>(f>=6?2:1))return;
    // A single inversion call site keeps the traversal stack shared between
    // missing-cell guesses, town models and both sampling orders.
    [loop]for(uint guess=task;guess<max(limit,share);guess+=share){
       uint pick=guess%limit;
       invert(model,f,pick+1,limit>share?1:(share-1-pick)/limit+1,limit>share?0:task/limit);
    }
}
