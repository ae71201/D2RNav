#include "packet.hlsli"
// One logical scanline at every resolution. Never infer the writing
// resolution from the texture produced by a later upscaling pass.
float2 sampleRB(float2 size, uint i) {
    float u = lineCentre(i);
    return Scene.Load(int3(int(mapX(u) * size.x), 0, 0)).rb;
}
float chroma(float2 s, uint i) {
    float2 c = sampleRB(s, i);
    return (c.r - c.g) / max(.04, c.r + c.g);
}
bool bitAt(float2 s, uint i) {
    float2 c = sampleRB(s, i);
    return c.r > c.g;
}
bool header(float2 s) {
    bool valid = chroma(s, 0) >= .135 && chroma(s, 1) <= -.135;
    [branch] if (valid) valid = chroma(s, 2) < -.135 && chroma(s, 3) > .135;
    return valid;
}
