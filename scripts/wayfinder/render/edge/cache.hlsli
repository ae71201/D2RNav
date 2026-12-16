// All offsets are word indices within one 256-word cluster. The final four
// words remain the original seed replica. Never inspect an older replica.
static const uint MU_START=168, MU_ROW=184, MU_RECORD=193;
static const uint MU_VIEW=249, MU_KEY=250, MU_END=251, MU_MAGIC=0x4D553701u;
static const uint2 MU_GRID=uint2(64,36);
uint muUsed(uint c) { return (c&63)+((c>>6)&1023)+((c>>16)&255)+(c>>24); }
uint muBin() {
    return muUsed(counts[1])<=MU_START?1u:muUsed(counts[2])<=MU_START?2u:
        muUsed(counts[3])<=MU_START?3u:0u;
}
uint muView(float2 pixels) {return uint(pixels.x)|(uint(pixels.y)<<16);}
uint muKey() {
    uint2 u=asuint(camera[21].xy), v=asuint(camera[23].xy);
    return (u.x*0x9e3779b9u ^ u.y*0x85ebca6bu ^ v.x*0xc2b2ae35u ^ v.y)
        ^ bins[0].words[WF_FILTERED] ^ (bins[0].words[WF_FRACTION]*16777619u)
        ^ bins[0].words[WF_SEED] ^ (bins[0].words[WF_AREA]*0x27d4eb2du)
        ^ bins[0].words[WF_FLAGS];
}
