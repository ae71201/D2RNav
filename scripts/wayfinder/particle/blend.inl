// The active guide material is a two-target weighted transparent billboard.
// Reconstruct its Accum/Revealage blend, then use the stock resolve DXBC.
bool additiveMode = false;
auto opaque = surface(sw, sh);
auto light = surface(sw, sh, DXGI_FORMAT_R16G16B16A16_FLOAT);
auto reveal = surface(sw, sh);
auto additive = surface(sw, sh, DXGI_FORMAT_R16G16B16A16_FLOAT);
ComPtr<ID3D11PixelShader> resolvePS;
makePS("resolve.dxbc", &resolvePS);

D3D11_BLEND_DESC blendDesc{};
blendDesc.IndependentBlendEnable = TRUE;
auto& sum = blendDesc.RenderTarget[0];
sum.BlendEnable = TRUE;
sum.RenderTargetWriteMask = D3D11_COLOR_WRITE_ENABLE_ALL;
sum.BlendOp = sum.BlendOpAlpha = D3D11_BLEND_OP_ADD;
sum.SrcBlend = sum.DestBlend = sum.SrcBlendAlpha = sum.DestBlendAlpha = D3D11_BLEND_ONE;
auto& transmittance = blendDesc.RenderTarget[1];
transmittance = sum;
transmittance.SrcBlend = transmittance.SrcBlendAlpha = D3D11_BLEND_ZERO;
transmittance.DestBlend = D3D11_BLEND_SRC_COLOR;
transmittance.DestBlendAlpha = D3D11_BLEND_INV_SRC_ALPHA;
ComPtr<ID3D11BlendState> weighted;
check(dev->CreateBlendState(&blendDesc, &weighted), "weighted transparency");
D3D11_SAMPLER_DESC pointDesc = ss;
pointDesc.Filter = D3D11_FILTER_MIN_MAG_MIP_POINT;
ComPtr<ID3D11SamplerState> pointSampler;
check(dev->CreateSamplerState(&pointDesc, &pointSampler), "stock resolve sampler");
auto beginLayers = [&]() {
    ID3D11ShaderResourceView* unbound[4]{};
    ctx->PSSetShaderResources(10, 4, unbound);
    ctx->UpdateSubresource(opaque.tex.Get(), 0, nullptr, pattern.data(), sw * 4, 0);
    const float zeroes[4]{}, ones[4]{1,1,1,1};
    ctx->ClearRenderTargetView(light.rtv.Get(), zeroes);
    ctx->ClearRenderTargetView(reveal.rtv.Get(), ones);
    ctx->ClearRenderTargetView(additive.rtv.Get(), zeroes);
    ID3D11RenderTargetView* targets[2] = {
        additiveMode ? additive.rtv.Get() : light.rtv.Get(), reveal.rtv.Get()
    };
    ctx->OMSetRenderTargets(additiveMode ? 1 : 2, targets, nullptr);
    ctx->OMSetBlendState(weighted.Get(), nullptr, ~0u);
};

// Sample the gap between arrow and text. In a black backing pixel the
// output must preserve the scene times 0.28, including on a bright scene.
auto sampleGap = [&](const Color& expected, float ratio) {
    UINT x = 872 * sw / W, y = 358 * sh / H;
    D3D11_BOX box{x, y, 0, x + 1, y + 1, 1};
    ctx->CopySubresourceRegion(readback.Get(), 0, 0, 0, 0, scene.tex.Get(), 0, &box);
    D3D11_MAPPED_SUBRESOURCE mapped{};
    check(ctx->Map(readback.Get(), 0, D3D11_MAP_READ, 0, &mapped), "panel sample");
    Color pixel = *static_cast<Color*>(mapped.pData);
    ctx->Unmap(readback.Get(), 0);
    for (int k = 0; k < 3; k++)
        if (std::abs(pixel[k] - ratio * expected[k]) > 1.1f) fail("incorrect panel opacity");
    printf("panel %d %d %d -> %d %d %d\n", expected[0], expected[1], expected[2],
           pixel[0], pixel[1], pixel[2]);
};

auto resolveLayers = [&](bool probe) {
    ctx->OMSetBlendState(nullptr, nullptr, ~0u);
    ctx->OMSetRenderTargets(1, scene.rtv.GetAddressOf(), nullptr);
    ctx->IASetInputLayout(nullptr);
    ctx->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
    ctx->VSSetShader(quadVS.Get(), nullptr, 0);
    ctx->PSSetShader(resolvePS.Get(), nullptr, 0);
    ctx->PSSetSamplers(0, 1, pointSampler.GetAddressOf());
    D3D11_RECT rect{0,0,sw,sh};
    ctx->RSSetScissorRects(1, &rect);
    ID3D11ShaderResourceView* layers[4] = {
        opaque.srv.Get(), light.srv.Get(), reveal.srv.Get(), additive.srv.Get()
    };
    if (probe) {
        const float white[4]{1,1,1,1};
        ctx->ClearRenderTargetView(opaque.rtv.Get(), white);
        ctx->PSSetShaderResources(10, 4, layers);
        ctx->Draw(3, 0);
        sampleGap({255,255,255,255}, additiveMode ? 1.f : .28f);
        ctx->UpdateSubresource(opaque.tex.Get(), 0, nullptr, pattern.data(), sw * 4, 0);
    }
    ctx->PSSetShaderResources(10, 4, layers);
    ctx->Draw(3, 0);
    if (probe)
        sampleGap(pattern[(358 * sh / H) * sw + 872 * sw / W], additiveMode ? 1.f : .28f);
    ID3D11ShaderResourceView* unbound[4]{};
    ctx->PSSetShaderResources(10, 4, unbound);
};
