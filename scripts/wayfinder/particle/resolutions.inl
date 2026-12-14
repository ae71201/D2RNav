// Compiled with the existing T5 replay's real vertex setup, PS 3591 and
// composition bindings. W/H are the actual output size; sw/sh are independent.
void testSize(ID3D11Device* dev, ID3D11DeviceContext* ctx, const path& dir,
              int sw, int sh, float zoom, D3D11_RECT display) {
    @setup@
    @geometry@
    @pattern@
    #include "blend.inl"
    float black[4]{0,0,0,1};
    ctx->ClearRenderTargetView(ui.rtv.Get(), black);
    auto input = readFile("resolutions/records.bin");
    std::ifstream list("resolutions/records.txt");
    std::string label;
    int index=0;
    std::vector<Color> stock;
    const int x0 = 822 * W / 1920, x1 = (1098 * W + 1919) / 1920;
    const int y0 = 258 * H / 1080, y1 = (430 * H + 1079) / 1080;
    while (list >> label) {
        if (input.size() < (index + 1) * 4096u) fail("missing test data");
        auto dataBin = srv(1024, input.data() + index++ * 4096);
        uint32_t used[4] = {uint32_t(label=="busy" ? 217 : 0) << 6, 0, 0, 0};
        auto countBin = srv(4, used);
        ctx->PSSetShaderResources(4, 1, countBin.GetAddressOf());
        ctx->PSSetShaderResources(5, 1, dataBin.GetAddressOf());
        beginLayers();
        // Preserve the same vertical field of view as the 1080 test.
        // A camera zoom alters billboard extent, never the panel shader.
        px = 20.f * H / 1080.f * zoom;
        bool candidate = true, ordinary = false;
        float expectX = 0, expectY = 0;
        @projection@
            ctx->PSSetShaderResources(13, 1, actor.GetAddressOf());
            ctx->Draw(4, 0);
        };
        if (label != "stock") bill(false);
        resolveLayers(false);
        ctx->RSSetViewports(1, &vp);
        ctx->RSSetScissorRects(1, &display);
        ctx->ClearRenderTargetView(dest.rtv.Get(), black);
        ctx->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
        @compose@
        auto actual = copy(dest);
        if (label == "stock") stock=actual;
        if (stock.empty()) fail("missing baseline");
        int changed=0, outside=0;
        for (int y=0; y<H; y++) for (int x=0; x<W; x++) {
            if (actual[y*W+x] == stock[y*W+x]) continue;
            changed++;
            if (x<x0 || x>=x1 || y<y0 || y>=y1) outside++;
        }
        std::printf("frame %s %s %d %d\n", dir.filename().string().c_str(), label.c_str(), changed, outside);
        if (!changed && label!="stock") continue;
        std::ofstream out(dir / (label+".rgba"), std::ios::binary);
        for (int y=y0; y<y1; y++) out.write((char*)&actual[y*W+x0], (x1-x0)*4);
        if (!out) fail("raw capture");
    }
    ctx->ClearState();
    ctx->Flush();
}

int main(int argc, char** argv) {
    if (argc!=2) fail("expected adapter");
    ComPtr<ID3D11Device> dev;
    ComPtr<ID3D11DeviceContext> ctx;
    createReplayDevice(std::string(argv[1])=="intel", &dev, &ctx);
    std::ifstream sizes("resolutions/sizes.txt");
    std::string id;
    int sw, sh;
    float zoom;
    D3D11_RECT visible{};
    while (sizes >> id >> W >> H >> sw >> sh >> zoom >>
           visible.left >> visible.top >> visible.right >> visible.bottom) {
        auto dir = path("resolutions") / argv[1] / id;
        testSize(dev.Get(), ctx.Get(), dir, sw, sh, zoom, visible);
        std::fflush(stdout);
    }
}
