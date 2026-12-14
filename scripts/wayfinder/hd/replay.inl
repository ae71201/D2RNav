        // h3ps/ps0 are bound to the HD14 production pass pair.
        // noedge is the same new renderer with tile rejection disabled.
        auto drawMap = [&](int i) {
            sr[0] = sr[2] = i == 0 ? h3surf.srv.Get() : resolved.srv.Get();
            ctx->PSSetShaderResources(10, 3, sr);
            ctx->PSSetShader(i == 0 ? h3ps.Get() : i == 1 ? composePS.Get() : noedge.Get(), nullptr, 0);
        };
        if (timed) measure(label, 2, drawMap, 3);
        drawMap(1);
        ctx->Draw(3, 0);
        auto actual = copy(dest);
        drawMap(2);
        ctx->Draw(3, 0);
        if (actual != copy(dest)) fail(std::string("tile layout differs: ") + label);
        // Compare against an untouched scene and the stock compose pass.
        // In all silent cases even the top rows must be byte-identical.
        if (!expectDot || (checkPacket && frame < 136)) {
            sr[0] = sr[2] = opaque.srv.Get();
            ctx->PSSetShaderResources(10, 3, sr);
            ctx->PSSetShader(baseline.Get(), nullptr, 0);
            ctx->Draw(3, 0);
            auto stock = copy(dest);
            if (!hasWire || busy || points.empty()) {
                if (stock != actual) fail(std::string("silent result differs: ") + label);
            } else {
                for (int y=0; y<32; ++y) for (int x=0; x<W; ++x) {
                    int j = y*W+x;
                    // Match the adaptive correction footprint in chroma.hlsl.
                    if ((y>=8 || x<88 || x>1831) && actual[j]!=stock[j])
                        fail("carrier leakage outside repaired area at "+std::to_string(x)+","+std::to_string(y));
                    if (actual[j][1]!=stock[j][1]) ++topGreen;
                    for (int c : {0,2})
                        topPeak=std::max(topPeak,abs(int(actual[j][c])-stock[j][c]));
                }
                if (!expectDot && !std::equal(actual.begin()+W*8,actual.end(),stock.begin()+W*8))
                    fail(std::string("map closed differs: ") + label);
            }
        }
        if (checkPacket && hasWire && !busy) {
            ++packets;
            const bool left = wire[frame*240+27] || wire[frame*240+28] || wire[frame*240+29];
            const bool right = wire[frame*240+30] || wire[frame*240+31];
            const int total = right ? 240 : left ? 192 : 120;
            D3D11_BOX row{0, 0, 0, UINT(sw), 2, 1};
            ctx->CopySubresourceRegion(readback.Get(),0,0,0,0,resolved.tex.Get(),0,&row);
            D3D11_MAPPED_SUBRESOURCE data{};
            check(ctx->Map(readback.Get(),0,D3D11_MAP_READ,0,&data),"map packet");
            for (int bit = 0; bit < total; ++bit) {
                if (bit>=120 && bit<192 && !left) continue;
                auto pixels = static_cast<Color*>(data.pData);
                const int column=bit<120?bit+72:bit<192?bit-120:bit+48;
                const int x=int((96.f+(column+.5f)*6.f)*sw/W);
                const auto p = pixels[x];
                if (abs(int(p[0])-p[2])<100 || (p[0]>p[2])!=bool(wire[frame*240+bit]))
                    fail("chroma mismatch frame "+std::to_string(frame)+" bit "+std::to_string(bit));
            }
            ctx->Unmap(readback.Get(),0);
        }
        int hits = 0;
        for (int i = 12 * W; i < W * H; ++i) {
            auto c = actual[i];
            if ((c[0] == 255 && c[1] == 196 && c[2] == 64) ||
                (c[0] == 133 && c[1] == 222 && c[2] == 255) ||
                (c[0] == 23 && c[1] == 212 && c[2] == 117)) ++hits;
        }
        if (bool(hits) != expectDot)
            fail(std::string("unexpected marker count: ") + label + " " + std::to_string(hits));
        if (keepImage && !intel) {
            std::ofstream out("timing/" + std::string(label) + "-" + std::to_string(sh) + ".rgba", std::ios::binary);
            out.write((char*)actual.data(), actual.size() * sizeof(Color));
        }
        ++checks;
    };
    std::vector<Point> home = {{219, 59, true}};
    auto selectFrame = [&](int i) {
        frame = i;
        hasWire = wire[i*240]!=0;
        bins = srv(1024, cases.data() + i * 4096);
        ctx->PSSetShaderResources(5, 1, bins.GetAddressOf());
    };
    for (int level = 1; level <= 136; ++level) {
        selectFrame(level - 1);
        bool visible = level != 73 && level != 108 && level < 131;
        for (bool on : {true, false}) {
            keepImage = on && (level == 4 || level == 59 || level == 76 || level == 80 || level == 102 || level == 110);
            run(std::to_string(level).c_str(), home, on, visible && on, 0, 0, true, false, true);
        }
    }
    keepImage = false;
    for (int level : {6, 76, 78, 80, 81, 92}) {
        selectFrame(level - 1);
        for (bool left : {true, false}) run(left ? "left" : "right", home, true, true, 0, 0, true, left);
    }
    for (int i = 136; i < int(cases.size()/4096); ++i) {
        selectFrame(i);
        run("motion", home, true, hasWire, 0, 0, true, false, true);
    }
    selectFrame(5);
    for (unsigned n : {216u,217u}) {
        busy=n>216;
        zero[0]=n<<6;
        counts=srv(4,zero);
        ctx->PSSetShaderResources(4,1,counts.GetAddressOf());
        run("busy",home,true,!busy,0,0,true,false,true);
    }
    busy=false;
    zero[0]=0; counts=srv(4,zero);
    ctx->PSSetShaderResources(4,1,counts.GetAddressOf());
    checkPacket = false;
    run("absent", {}, true, false, 0, 0, true, false, true);
    corrupt = true;
    run("badCRC", home, true, false, 0, 0, true, false, true);
    corrupt = false;
    timed = true;
    // Rotate the four scenes so a single background workload or a clock
    // transition does not dominate the samples for one view.
    for (int trial = 0; !intel && trial < 3; ++trial) {
        for (int pass = 0; pass < 4; ++pass) {
            const int view = (trial + pass) % 4;
            selectFrame(view == 3 ? 79 : 5);
            const char* names[] = {"native", "closed", "corner", "city"};
            run(names[view], home, view != 1, view != 1, 0, 0, true, view == 2, view != 2);
        }
    }
    printf("Passed %d frames, %d packets, peak %d, green %d, scene height %d\n", checks, packets, topPeak, topGreen, sh);
}
