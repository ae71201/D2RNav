// Offline layout reference only. No grid or reticle is included in the mod.
cbuffer Frame : register(b3) { float4 camera[24]; }

float4 vertex(uint i : SV_VertexID, out float2 uv : TEXCOORD0) : SV_Position {
    uv = float2((i << 1) & 2, i & 2);
    return float4(uv * float2(2,-2) + float2(-1,1), 0, 1);
}

float4 ground(float4 pixel : SV_Position) : SV_Target {
    float2 p=abs(pixel.xy-camera[1].xy*.5);
    float scale=clamp(camera[1].y/1080.,.8,2.5);
    float stepPx=round(54.*scale);
    float2 cell=round(p/stepPx);
    float2 dist=abs(p-cell*stepPx);
    float2 weight=saturate(.5+.75*scale-dist);
    float2 ink=weight*lerp(9.,16.,float2((uint2(cell)&3)==0));
    float3 base=float3(18.,22.,28.)+max(ink.x,ink.y);
    float crossArm=saturate(.5+scale-min(p.x,p.y));
    // Retain a tiny origin at 640x480, even with the frame moved to
    // its upper/lower limit. This is only a reference, never a target.
    float armLength=clamp(camera[1].y/60.-5.,2.5,10.*scale);
    float reach=max(p.x,p.y);
    float gap=armLength<5. ? -1. : 2.*scale;
    float reticle=crossArm*saturate(reach-gap)*saturate(armLength-reach);
    return float4(lerp(base,float3(148.,158.,171.),reticle)/255.,1.);
}
