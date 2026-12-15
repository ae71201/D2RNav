// Developer preview only. Consume one complete Resolve PS and WF1 record per
// request. The daylight/ground texture is procedural and all SRVs are local.
#define NOMINMAX
#include <windows.h>
#include <d3d11.h>
#include <d3dcompiler.h>
#include <wrl/client.h>
#include <array>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <fcntl.h>
#include <io.h>
#include <vector>

using Microsoft::WRL::ComPtr;

[[noreturn]] void fail(const char* what, HRESULT status = E_INVALIDARG) {
    std::fprintf(stderr, "%s (HRESULT 0x%08lx)\n", what, static_cast<unsigned long>(status));
    std::exit(1);
}
void check(HRESULT result, const char* what) {
    if (FAILED(result)) fail(what, result);
}

ComPtr<ID3DBlob> compile(const char* name, const char* model) {
    ComPtr<ID3DBlob> code, diagnostics;
    HRESULT hr = D3DCompileFromFile(L"backdrop.hlsl", nullptr, nullptr, name, model,
                                    D3DCOMPILE_WARNINGS_ARE_ERRORS, 0, &code, &diagnostics);
    if (FAILED(hr) && diagnostics)
        std::fwrite(diagnostics->GetBufferPointer(), 1, diagnostics->GetBufferSize(), stderr);
    check(hr, name);
    return code;
}

struct Surface {
    ComPtr<ID3D11Texture2D> data;
    ComPtr<ID3D11RenderTargetView> target;
    ComPtr<ID3D11ShaderResourceView> view;
};

struct Capture {
    std::array<uint32_t, 4> counts;
    std::array<uint32_t, 1024> bins;
};
static_assert(sizeof(Capture) == 4112);

class Preview {
    ComPtr<ID3D11Device> dev;
    ComPtr<ID3D11DeviceContext> ctx;
    ComPtr<ID3D11VertexShader> vs;
    ComPtr<ID3D11PixelShader> background, shader;
    ComPtr<ID3D11SamplerState> sampler;
    ComPtr<ID3D11Buffer> camera, counts, bins;
    ComPtr<ID3D11ShaderResourceView> countView, binView;
    ComPtr<ID3D11Texture2D> stage;
    Surface opaque, dest, zero, one;
    std::vector<char> last;
    UINT width = 0, height = 0, backdrop = ~0u;

    Surface surface(UINT w, UINT h) {
        Surface s;
        D3D11_TEXTURE2D_DESC d{};
        d.Width = w; d.Height = h;
        d.MipLevels = d.ArraySize = d.SampleDesc.Count = 1;
        d.Format = DXGI_FORMAT_R8G8B8A8_UNORM;
        d.BindFlags = D3D11_BIND_RENDER_TARGET | D3D11_BIND_SHADER_RESOURCE;
        check(dev->CreateTexture2D(&d, nullptr, &s.data), "texture");
        check(dev->CreateShaderResourceView(s.data.Get(), nullptr, &s.view), "texture SRV");
        check(dev->CreateRenderTargetView(s.data.Get(), nullptr, &s.target), "RTV");
        return s;
    }

    void buffer(UINT stride, ID3D11Buffer** buf, ID3D11ShaderResourceView** view) {
        D3D11_BUFFER_DESC d{};
        d.ByteWidth = stride * 4;
        d.StructureByteStride = stride;
        d.MiscFlags = D3D11_RESOURCE_MISC_BUFFER_STRUCTURED;
        d.BindFlags = D3D11_BIND_SHADER_RESOURCE;
        check(dev->CreateBuffer(&d, nullptr, buf), "structured buffer");
        check(dev->CreateShaderResourceView(*buf, nullptr, view), "structured SRV");
    }

    void resize(UINT w, UINT h) {
        ctx->OMSetRenderTargets(0, nullptr, nullptr);
        opaque = {}; dest = {}; stage.Reset();
        width = w; height = h; backdrop = ~0u;
        opaque = surface(w,h);
        dest = surface(w,h);
        D3D11_TEXTURE2D_DESC d{};
        dest.data->GetDesc(&d);
        d.Usage = D3D11_USAGE_STAGING;
        d.BindFlags = 0;
        d.CPUAccessFlags = D3D11_CPU_ACCESS_READ;
        check(dev->CreateTexture2D(&d, nullptr, &stage), "readback surface");
        D3D11_VIEWPORT vp{0,0,float(w),float(h),0,1};
        ctx->RSSetViewports(1, &vp);
        // Preserve the exact float32 camera projection from nav_replay.cpp
        // at 1080p so the physical layout cache key is actually exercised.
        std::array<float, 96> b{};
        b[4] = float(w); b[5] = float(h); b[6] = 1.f/w; b[7] = 1.f/h;
        b[84] = 28.8f * (h/1080.f) / w; b[92] = -b[84];
        b[85] = b[93] = -14.4f/1080;
        ctx->UpdateSubresource(camera.Get(), 0, nullptr, b.data(), 0, 0);
    }

public:
    explicit Preview(bool warp) {
        auto create = [&](D3D_DRIVER_TYPE type) {
            constexpr D3D_FEATURE_LEVEL level = D3D_FEATURE_LEVEL_11_0;
            return D3D11CreateDevice(nullptr, type, nullptr, D3D11_CREATE_DEVICE_SINGLETHREADED,
                &level, 1, D3D11_SDK_VERSION, &dev, nullptr, &ctx);
        };
        if (warp || FAILED(create(D3D_DRIVER_TYPE_HARDWARE)))
            check(create(D3D_DRIVER_TYPE_WARP), "D3D11 WARP");
        auto v = compile("vertex", "vs_5_0"), p = compile("ground", "ps_5_0");
        check(dev->CreateVertexShader(v->GetBufferPointer(), v->GetBufferSize(), nullptr, &vs), "preview VS");
        check(dev->CreatePixelShader(p->GetBufferPointer(), p->GetBufferSize(), nullptr, &background), "ground PS");
        D3D11_BUFFER_DESC cb{};
        cb.ByteWidth = 96 * sizeof(float); cb.BindFlags = D3D11_BIND_CONSTANT_BUFFER;
        check(dev->CreateBuffer(&cb, nullptr, &camera), "camera");
        buffer(4, &counts, &countView);
        buffer(1024, &bins, &binView);
        D3D11_SAMPLER_DESC s{};
        s.Filter = D3D11_FILTER_MIN_MAG_MIP_POINT;
        s.AddressU = s.AddressV = s.AddressW = D3D11_TEXTURE_ADDRESS_CLAMP;
        s.MaxLOD = D3D11_FLOAT32_MAX;
        check(dev->CreateSamplerState(&s, &sampler), "sampler");
        ctx->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
        ctx->VSSetShader(vs.Get(), nullptr, 0);
        ctx->PSSetSamplers(0, 1, sampler.GetAddressOf());
        ctx->PSSetConstantBuffers(3, 1, camera.GetAddressOf());
        // Only the scene layer varies. Empty transparent and additive
        // inputs can be constant one-pixel textures even at UHD resolution.
        zero = surface(1,1); one = surface(1,1);
        constexpr float black[] = {0,0,0,0}, white[] = {1,1,1,1};
        ctx->ClearRenderTargetView(zero.target.Get(), black);
        ctx->ClearRenderTargetView(one.target.Get(), white);
    }

    void draw(UINT w, UINT h, UINT style, const Capture& frame, const std::vector<char>& code) {
        if (w != width || h != height) resize(w,h);
        if (last != code) {
            check(dev->CreatePixelShader(code.data(), code.size(), nullptr, &shader), "Resolve PS");
            last = code;
        }
        if (style != backdrop) {
            if (style == 0) {
                ctx->OMSetRenderTargets(1, opaque.target.GetAddressOf(), nullptr);
                ctx->PSSetShader(background.Get(), nullptr, 0);
                ctx->Draw(3, 0);
            } else {
                const float dark[] = {24/255.f,29/255.f,34/255.f,1};
                const float light[] = {218/255.f,220/255.f,224/255.f,1};
                ctx->ClearRenderTargetView(opaque.target.Get(), style == 1 ? dark : light);
            }
            backdrop = style;
        }
        ctx->UpdateSubresource(counts.Get(), 0, nullptr, frame.counts.data(), 0, 0);
        ctx->UpdateSubresource(bins.Get(), 0, nullptr, frame.bins.data(), 0, 0);
        ctx->OMSetRenderTargets(1, dest.target.GetAddressOf(), nullptr);
        ID3D11ShaderResourceView* records[] = {countView.Get(), binView.Get()};
        ID3D11ShaderResourceView* layers[] = {opaque.view.Get(), zero.view.Get(), one.view.Get(), zero.view.Get()};
        ctx->PSSetShaderResources(4, 2, records);
        ctx->PSSetShaderResources(10, 4, layers);
        ctx->PSSetShader(shader.Get(), nullptr, 0);
        ctx->Draw(3, 0);
        ID3D11ShaderResourceView* empty[4] = {};
        ctx->PSSetShaderResources(4, 2, empty);
        ctx->PSSetShaderResources(10, 4, empty);
        ctx->CopyResource(stage.Get(), dest.data.Get());
        D3D11_MAPPED_SUBRESOURCE m{};
        check(ctx->Map(stage.Get(), 0, D3D11_MAP_READ, 0, &m), "map");
        for (UINT y = 0; y < h; ++y) {
            const char* row = static_cast<char*>(m.pData) + y * m.RowPitch;
            if (std::fwrite(row, 4, w, stdout) != w) fail("write frame");
        }
        ctx->Unmap(stage.Get(), 0);
        std::fflush(stdout);
    }
};

int main(int argc, char**) {
    _setmode(_fileno(stdin), _O_BINARY);
    _setmode(_fileno(stdout), _O_BINARY);
    Preview preview(argc > 1);
    UINT header[4];
    while (std::fread(header, sizeof(header), 1, stdin) == 1) {
        const auto [w, h, style, size] = header;
        if (w < 640 || h < 480 || w > 4096 || h > 2160 || style > 2 || size < 32 || size > 2*1024*1024)
            fail("invalid preview input");
        Capture capture;
        std::vector<char> code(size);
        if (std::fread(&capture, sizeof(capture), 1, stdin) != 1 ||
            std::fread(code.data(), size, 1, stdin) != 1) fail("incomplete preview input");
        preview.draw(w,h,style,capture,code);
    }
    return 0;
}
