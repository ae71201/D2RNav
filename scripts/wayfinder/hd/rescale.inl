// There is no temporal filter in this fixture. A clamped bilinear
    // pass is sufficient to expose cross-row contamination on its own.
    const char* resample = R"(
    Texture2D<float4> image:register(t10);
    SamplerState linearClamp:register(s0);
    cbuffer Offset:register(b5) { float4 shift; }
    float4 main(float4 p:SV_Position,float2 uv:TEXCOORD1):SV_Target {
        // Only perturb the top transport. Preserve the same background
        // under the antialiased marks so an exact pixel comparison is valid.
        return image.SampleLevel(linearClamp,uv+(p.y < 16 ? shift.xy : 0),0);
    })";
    code.Reset();
    check(D3DCompile(resample,strlen(resample),nullptr,nullptr,nullptr,"main","ps_5_0",0,0,
                     &code,nullptr),"compile resample");
    ComPtr<ID3D11PixelShader> scalePS;
    check(dev->CreatePixelShader(code->GetBufferPointer(),code->GetBufferSize(),nullptr,&scalePS),"resample");
    auto expanded=surface();
    auto offsetCB=buffer(16,D3D11_BIND_CONSTANT_BUFFER,nullptr);
    const int areas=137;
    int total[areas]{},drops[2][areas]{},wrong[areas]{},peak[areas]{},fixedDrops[areas]{};
    const uint32_t* selected=nullptr;
