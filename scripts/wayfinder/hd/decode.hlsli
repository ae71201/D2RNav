// Resolve uses the same decoder as compose, but samples the physical cells.
// Use four adjacent probes per iteration in resolve. Compose knows every
// sample address at compile time, so the GPU can overlap texture reads.
#ifdef TILE_HINT
#define READ_BIT(i) uint(sampleBit((i), src, bias) > 0)
#define READ_LOOP [loop]
#else
#define READ_BIT(i) uint(bitAt(src, (i)))
#define READ_LOOP [unroll]
#endif
bool readPacket(float2 src, float2 bias, out uint meta, out uint4 a, out uint4 b) {
    meta = 0; a = 0; b = 0;
    READ_LOOP for (uint m=0; m<32; m+=4) {
        uint i = 16 + m;
        uint chunk = READ_BIT(i) | (READ_BIT(i+1)<<1) | (READ_BIT(i+2)<<2) | (READ_BIT(i+3)<<3);
        meta |= chunk << m;
    }
    uint level = meta & 255, mask = (meta >> 8) & 255, approx = (meta >> 16) & 255;
    if (!level || level > 136 || !mask || (approx & ~mask)) return false;
#ifdef TILE_HINT
    [loop] while (mask) {
        uint slot = firstbitlow(mask);
        uint word = 0;
        [loop] for (uint k=0; k<24; k+=4) {
            uint i = 48 + slot*24 + k;
            uint chunk = READ_BIT(i) | (READ_BIT(i+1)<<1) | (READ_BIT(i+2)<<2) | (READ_BIT(i+3)<<3);
            word |= chunk << k;
        }
        a = slot == uint4(0,1,2,3) ? word : a;
        b = slot == uint4(4,5,6,7) ? word : b;
        mask &= mask - 1;
    }
    return true;
#else
    [unroll] for (uint slot=0; slot<8; ++slot) {
        [branch] if ((mask >> slot) & 1u) {
            uint word = 0;
            [unroll] for (uint k=0; k<24; ++k) word |= READ_BIT(48 + slot*24 + k) << k;
            if (slot<4) a[slot&3] = word;
            else b[slot&3] = word;
        }
    }
    uint crc = 0;
    [unroll] for (uint j = 0; j < 12; ++j) crc |= READ_BIT(4 + j) << j;
    return crc == checksum12(meta, a, b);
#endif
}
#undef READ_BIT
#undef READ_LOOP
