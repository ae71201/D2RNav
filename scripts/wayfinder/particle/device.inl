// Included before main in the D3D11 replay only. Never substitute WARP for
// the requested GPU, and record the actual device even on the default path.
#include <dxgi1_2.h>
#pragma comment(lib, "dxgi.lib")

void createReplayDevice(bool intel, ID3D11Device** dev, ID3D11DeviceContext** ctx) {
    ComPtr<IDXGIAdapter1> selected;
    if (intel) {
        ComPtr<IDXGIFactory1> factory;
        check(CreateDXGIFactory1(IID_PPV_ARGS(&factory)), "DXGI factory");
        for (UINT i = 0;; ++i) {
            HRESULT hr = factory->EnumAdapters1(i, selected.ReleaseAndGetAddressOf());
            if (hr == DXGI_ERROR_NOT_FOUND) fail("Intel hardware adapter unavailable");
            check(hr, "enumerate adapters");
            DXGI_ADAPTER_DESC1 desc{};
            check(selected->GetDesc1(&desc), "adapter info");
            if (!(desc.Flags & DXGI_ADAPTER_FLAG_SOFTWARE) && desc.VendorId == 0x8086) break;
        }
    }
    check(D3D11CreateDevice(selected.Get(), intel ? D3D_DRIVER_TYPE_UNKNOWN : D3D_DRIVER_TYPE_HARDWARE,
                            nullptr, 0, nullptr, 0, D3D11_SDK_VERSION, dev, nullptr, ctx), "D3D11 device");
    ComPtr<IDXGIDevice> dxgi;
    ComPtr<IDXGIAdapter> actual;
    check((*dev)->QueryInterface(IID_PPV_ARGS(&dxgi)), "D3D11 DXGI device");
    check(dxgi->GetAdapter(&actual), "D3D11 adapter");
    DXGI_ADAPTER_DESC info{};
    check(actual->GetDesc(&info), "D3D11 adapter info");
    if (intel && info.VendorId != 0x8086) fail("Unexpected D3D11 adapter");
    char name[512]{};
    WideCharToMultiByte(CP_UTF8, 0, info.Description, -1, name, sizeof(name), nullptr, nullptr);
    std::printf("adapter %04x:%04x %s\n", info.VendorId, info.DeviceId, name);
    std::fflush(stdout);
}
