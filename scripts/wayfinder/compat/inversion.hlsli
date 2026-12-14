// Input coefficients use two's-complement pairs in (low, high) order.
// Both arms evaluate the same residue ring, modulo 2^64.
static const uint marshMul=0x6ac690c5u;
#ifdef NATIVE_WIDE
uint64_t asWide(uint2 a){return (uint64_t(a.y)<<32)|a.x;}
uint2 halves(uint64_t a){return uint2(uint(a),uint(a>>32));}
uint2 wideAdd(uint2 a,uint2 b){return halves(asWide(a)+asWide(b));}
uint2 wideMul(uint2 a,uint2 b){return halves(asWide(a)*asWide(b));}
uint2 fullProduct(uint a,uint b){return halves(uint64_t(a)*b);}
uint2 next64(uint2 a){return halves(uint64_t(a.x)*marshMul+a.y);}
#else
// HD13 already uses this 16-bit partial-product implementation for map RNG.
uint hiProduct(uint a,uint b);
uint2 fullProduct(uint a,uint b){return uint2(a*b,hiProduct(a,b));}
uint2 wideAdd(uint2 a,uint2 b){
    uint low=a.x+b.x;
    return uint2(low,a.y+b.y+uint(low<a.x));
}
uint2 wideMul(uint2 a,uint2 b){
    return uint2(a.x*b.x,hiProduct(a.x,b.x)+a.x*b.y+a.y*b.x);
}
uint2 next64(uint2 a){return wideAdd(fullProduct(a.x,marshMul),uint2(a.y,0));}
#endif

uint2 negateWide(uint2 a){return uint2(0u-a.x,~a.y+uint(a.x==0));}

// floor((signedSlope * inputWord + fraction) / 2^32).
// The magnitude of each slope is strictly below 2^32. The shifted
// quotient may require 33 signed bits, including the sign extension.
uint2 projected(uint2 slope,uint inputWord,uint fraction){
    uint2 p=fullProduct(slope.x,inputWord);
    uint q=p.y+uint(p.x+fraction<p.x)+slope.y*inputWord;
    return uint2(q,slope.y & (0u-uint(q!=0)));
}

struct Plane {
    uint2 firstX, firstY, colX, colY, rowX, rowY;
    uint width, height;
};

Plane planeAt(uint k,uint u0){
    // Generated only for 4, 6..11, 16, 25, 37, 41. The build checks campMeta.
    uint j=k==4?0:k<=11?k-5:k==16?7:k==25?8:k==37?9:10;
    uint4 c=basis[4*j],r=basis[4*j+1],origin=basis[4*j+2],meta=basis[4*j+3];
    uint2 i=projected(negateWide(r.xy),u0,meta.x);
    uint2 t=projected(c.xy,u0,meta.y);
    Plane p;
    p.colX=c.xy;p.colY=c.zw;p.rowX=r.xy;p.rowY=r.zw;
    p.firstX=wideAdd(origin.xy,wideAdd(wideMul(i,c.xy),wideMul(t,r.xy)));
    p.firstY=wideAdd(origin.zw,wideAdd(wideMul(i,c.zw),wideMul(t,r.zw)));
    p.firstY=wideAdd(p.firstY,negateWide(fullProduct(marshMul,u0)));
    p.width=meta.z;p.height=meta.w;
    return p;
}
