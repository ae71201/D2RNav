// Included in the staged T3 draw fixture. Only the billboard draws fall
// between the timestamp queries, excluding the regular UI and readback.
auto timeDraw = [&](const char* label, ID3D11PixelShader* oldPS, ID3D11PixelShader* newPS) {
    constexpr int batch = 64;
    auto query = [&](D3D11_QUERY type) {
        D3D11_QUERY_DESC desc{type, 0};
        ComPtr<ID3D11Query> q;
        check(dev->CreateQuery(&desc, &q), "create timestamp");
        return q;
    };
    auto read = [&](auto& q, auto& data) {
        HRESULT hr;
        while ((hr = ctx->GetData(q.Get(), &data, sizeof(data), 0)) == S_FALSE) Sleep(1);
        check(hr, "read timestamp");
    };
    auto interval = query(D3D11_QUERY_TIMESTAMP_DISJOINT);
    auto start = query(D3D11_QUERY_TIMESTAMP);
    auto stop = query(D3D11_QUERY_TIMESTAMP);
    auto measure = [&](ID3D11PixelShader* ps) {
        ctx->PSSetShaderResources(5, 1, ps == oldPS ? oracleBin.GetAddressOf() : dataBin.GetAddressOf());
        ctx->PSSetShader(ps, nullptr, 0);
        ctx->Draw(4, 0);
        ctx->Begin(interval.Get());
        ctx->End(start.Get());
        for (int i = 0; i < batch; ++i) ctx->Draw(4, 0);
        ctx->End(stop.Get());
        ctx->End(interval.Get());
        D3D11_QUERY_DATA_TIMESTAMP_DISJOINT freq{};
        UINT64 x, y;
        read(interval, freq);
        read(start, x);
        read(stop, y);
        return freq.Disjoint || !freq.Frequency ? -1. : (y - x) * 1e6 / freq.Frequency / batch;
    };
    std::vector<double> before, after;
    for (int i = 0; i < 37; i++) {
        double a = measure(i % 2 ? newPS : oldPS);
        double b = measure(i % 2 ? oldPS : newPS);
        if (i < 4 || a <= 0 || b <= 0) continue;
        before.push_back(i % 2 ? b : a);
        after.push_back(i % 2 ? a : b);
    }
    if (before.size() < 25) fail("insufficient valid GPU timings");
    std::sort(before.begin(), before.end());
    std::sort(after.begin(), after.end());
    std::printf("timing %s %.5f %.5f us, %zu pairs\n", label, before[before.size() / 2],
                after[after.size() / 2], before.size());
    ctx->PSSetShader(newPS, nullptr, 0);
    ctx->PSSetShaderResources(5, 1, dataBin.GetAddressOf());
};
