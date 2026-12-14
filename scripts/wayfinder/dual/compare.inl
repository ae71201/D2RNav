// Both releases' billboard draws use VS301 / PS3591. Stock and T5
    // retain the game's resolve and compose stages. Only HD replaces them.
    ComPtr<ID3D11VertexShader> stockVS;
    auto vsBytes=readFile("../compare/vs_transparent_resolve.bin.cso");
    check(dev->CreateVertexShader(vsBytes.data(),vsBytes.size(),nullptr,&stockVS),"stock resolve VS");
    ComPtr<ID3D11PixelShader> stockPS, guide;
    makePS("../compare/ps_transparent_resolve.bin.cso",&stockPS);
    makePS("../particle/fixture/ps3591.dxbc",&guide);
    auto guideActor=texture("../mods/D2RNavP/D2RNavP.mpq/data/hd/env/guide_panel/textures/e.texture");
    Pose head{};
    std::ifstream motion("../particle/motion.txt");
    if(!(motion>>head.slot>>head.x>>head.y>>head.z>>head.size>>head.rgba[0]>>head.rgba[1]>>head.rgba[2]>>head.rgba[3]))fail("T5 pose");
    if(memcmp(head.rgba,poses[0].rgba,16))fail("colour mismatch");
    @blend@
    UINT stride=112,offset=0;
    @camera@
    auto setupQuad=[&](Pose p){
        p.y+=4.6f;
        @quad@
        return buffer(sizeof(quad),D3D11_BIND_VERTEX_BUFFER,quad);
    };
    auto guideVB=setupQuad(head), carrierVB=setupQuad(poses[0]);
    auto captures=readFile("../frames.bin");
    if(captures.size()!=136*4096)fail("wrong frame count");
    const float ones[4]={1,1,1,1};
    D3D11_RECT whole{0,0,W,H};
    ctx->RSSetScissorRects(1,&whole);
    ctx->PSSetSamplers(0,1,sampler.GetAddressOf());
    ctx->PSSetSamplers(1,1,sampler.GetAddressOf());
    ctx->PSSetSamplers(2,1,sampler.GetAddressOf());
    ctx->PSSetSamplers(8,1,sampler.GetAddressOf());
    ctx->PSSetConstantBuffers(4,1,cbOpt.GetAddressOf());
    ctx->PSSetConstantBuffers(10,1,cbScreen.GetAddressOf());
    auto draw=[&](int mode){
        bool hd=mode==2;
        ID3D11ShaderResourceView* unbound[4]={};
        ctx->PSSetShaderResources(10,4,unbound);
        ctx->ClearRenderTargetView(scene.rtv.Get(),emptyCol);
        ctx->ClearRenderTargetView(normal.rtv.Get(),ones);
        if(mode){
            ID3D11RenderTargetView* targets[2]={scene.rtv.Get(),normal.rtv.Get()};
            ctx->OMSetRenderTargets(2,targets,nullptr);
            ctx->OMSetBlendState(weighted.Get(),nullptr,~0u);
            ctx->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLESTRIP);
            ctx->IASetInputLayout(il.Get());
            ctx->IASetVertexBuffers(0,1,hd?carrierVB.GetAddressOf():guideVB.GetAddressOf(),&stride,&offset);
            ctx->VSSetShader(realVS.Get(),nullptr,0);
            ctx->VSSetConstantBuffers(3,1,cbCamera.GetAddressOf());
            ctx->PSSetShader(hd?modelPS.Get():guide.Get(),nullptr,0);
            ctx->PSSetShaderResources(13,1,hd?actor.GetAddressOf():guideActor.GetAddressOf());
            ctx->Draw(4,0);
            ctx->OMSetBlendState(nullptr,nullptr,~0u);
        }
        ctx->OMSetRenderTargets(1,resolved.rtv.GetAddressOf(),nullptr);
        ctx->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLESTRIP);
        ctx->IASetInputLayout(input.Get());
        ctx->IASetVertexBuffers(0,1,field.GetAddressOf(),&stride,&offset);
        ctx->VSSetShader(hd?rvs.Get():stockVS.Get(),nullptr,0);
        ctx->VSSetConstantBuffers(3,1,rectCB.GetAddressOf());
        ctx->PSSetShader(hd?rps.Get():stockPS.Get(),nullptr,0);
        ID3D11ShaderResourceView* layers[]={padded.srv.Get(),scene.srv.Get(),normal.srv.Get(),black.srv.Get()};
        ctx->PSSetShaderResources(10,4,layers);
        ctx->Draw(4,0);
        ctx->OMSetRenderTargets(1,dest.rtv.GetAddressOf(),nullptr);
        ctx->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
        ctx->IASetInputLayout(nullptr);
        ctx->VSSetShader(quadVS.Get(),nullptr,0);
        ctx->PSSetShader(hd?composePS.Get():baseline.Get(),nullptr,0);
        ID3D11ShaderResourceView* sr[]={resolved.srv.Get(),ui.srv.Get(),resolved.srv.Get()};
        ctx->PSSetShaderResources(10,3,sr);
        ctx->Draw(3,0);
    };
    auto query=[&](D3D11_QUERY kind){
       D3D11_QUERY_DESC d{kind,0}; ComPtr<ID3D11Query> q;
       check(dev->CreateQuery(&d,&q),"timestamp");return q;
    };
    auto freq=query(D3D11_QUERY_TIMESTAMP_DISJOINT);
    ComPtr<ID3D11Query> stamps[6];
    for(auto& q:stamps)q=query(D3D11_QUERY_TIMESTAMP);
    auto read=[&](auto& q,auto& value){
        HRESULT hr;
        while((hr=ctx->GetData(q.Get(),&value,sizeof(value),0))==S_FALSE)Sleep(0);
        check(hr,"timestamp result");
    };
    int batch=intel?1:(H>=2160?5:12);
    int samples=intel?30:60;
    struct Case {int level;const char *name;bool mapOn, capturedCenter;};
    Case runs[]={{6,"closed",false,true},{6,"four",true,true},{80,"six",true,true},{6,"corner",true,false}};
    for(auto [level,name,mapOn,capturedCenter]:runs){
        auto bin=srv(1024,captures.data()+4096*(level-1));
        ctx->PSSetShaderResources(5,1,bin.GetAddressOf());
        bool multiple=true;
        @map@
        ctx->UpdateSubresource(ui.tex.Get(),0,nullptr,m.data(),W*4,0);
        // Reject timings from an invisible guide or a failed map decode.
        draw(0);auto native=copy(dest);
        for(int mode=1;mode<=2;++mode){
            draw(mode);auto out=copy(dest);
            int changed=0;
            for(int i=16*W;i<W*H;++i) changed+=out[i]!=native[i];
            printf("check %s %d %d\n",name,mode,changed);
            if((changed>50)!=(mode==1||mapOn))fail("unexpected navigation output");
        }
        for(int j=-12;j<samples;++j){
            ctx->Begin(freq.Get());
            for(int k=0;k<3;k++){
                int i=((j+12)+(j%2?2-k:k))%3;
                ctx->End(stamps[2*i].Get());
                for(int b=0;b<batch;b++)draw(i);
                ctx->End(stamps[2*i+1].Get());
            }
            ctx->End(freq.Get());
            D3D11_QUERY_DATA_TIMESTAMP_DISJOINT f{};read(freq,f);
            if(f.Disjoint||j<0)continue;
            double times[3];
            for(int i=0;i<3;++i){
                UINT64 x,y;read(stamps[2*i],x);read(stamps[2*i+1],y);
                times[i]=(y-x)*1.e6/f.Frequency/batch;
            }
            printf("sample %s %.5f %.5f %.5f\n",name,times[0],times[1],times[2]);
        }
        fflush(stdout);
    }
}
