// Both operands are pure map expressions. Keep short-circuit semantics
// for legacy shaders, while Pixel may lower these to a single predicate.
#ifdef WF_PIXEL_MAP
#define WF_BOTH(a,b) and(bool(a),bool(b))
#define WF_EITHER(a,b) or(bool(a),bool(b))
#else
// Deliberately preserve the original infix tokens and associativity.
// Keep explicit parentheses around mixed operators at each call site.
#define WF_BOTH(a,b) a && b
#define WF_EITHER(a,b) a || b
#endif
uint fetch(uint i){return lookup[i>>2][i&3];}
// Keep a runtime unit stride for map loops. Some drivers expand even
// [loop] RNG walks with a constant stride. Lane 0 publishes one before
// the first group barrier and reads it once before map evaluation.
groupshared uint mapStep;
static uint stepOnce;
#define LOOP [loop]
#define UNROLL [unroll]
#define LOW_BIT(v) uint(firstbitlow(v))
#define HIGH_PRODUCT(a,b) hiProduct(a,b)
int2 unpack(uint p){return int2(p&65535,p>>16);}
uint pack(int2 p){return uint(p.x)|(uint(p.y)<<16);}
#ifdef WF_PIXEL_MAP
bool inside(int2 a,int2 origin,int2 dim){return and(all(a>=origin),all(a-origin<dim));}
#else
bool inside(int2 a,int2 origin,int2 dim){return WF_BOTH(all(a>=origin),all(a-origin<dim));}
#endif
static uint game,area,board,court;
static int2 orig,span,person;
#ifdef WF_PIXEL_MAP
// Scratch is private to the publisher after the final room scan.
static const uint PIN_BASE=944u;
#else
static uint4 pins,extraPins;
#endif
static uint approximate;
uint2 levelRng(uint id){return uint2(game*0x6ac690c5u+666u+id,666);}
// Keep the exact 16-bit partial products in HLSL. The final DXIL linker
// substitutes the high half of the two-word UMul operation.
[noinline] uint hiProduct(uint a,uint b) {
    uint a0=a&65535,a1=a>>16,b0=b&65535,b1=b>>16;
    uint mid=a0*b1+((a0*b0)>>16);
    return a1*b1+(mid>>16)+((a1*b0+(mid&65535))>>16);
}
uint roll(inout uint2 state) {
    uint product=state.x*0x6ac690c5u;
    state=uint2(product+state.y,hiProduct(state.x,0x6ac690c5u)+(product+state.y<product));
    return state.x;
}
uint2 newRoom(inout uint2 level){
    uint2 room=uint2(roll(level),666);roll(room);return room;
}
#ifdef WF_WALK
#include "walk_graph.hlsli"
#endif
