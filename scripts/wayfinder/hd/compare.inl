auto scaledMap=[&](Surface& original, ID3D11PixelShader* ps,float dx,float dy) {
            ID3D11ShaderResourceView* clearSRV[3]{};
            ctx->PSSetShaderResources(10,3,clearSRV);
            ctx->OMSetRenderTargets(1,expanded.rtv.GetAddressOf(),nullptr);
            float shift[4]={dx/sw,dy/sh,0,0};
            ctx->UpdateSubresource(offsetCB.Get(),0,nullptr,shift,0,0);
            ctx->PSSetConstantBuffers(5,1,offsetCB.GetAddressOf());
            ctx->PSSetShaderResources(10,1,original.srv.GetAddressOf());
            ctx->PSSetShader(scalePS.Get(),nullptr,0);
            ctx->Draw(3,0);
            ctx->OMSetRenderTargets(1,dest.rtv.GetAddressOf(),nullptr);
            sr[0]=sr[2]=expanded.srv.Get();
            ctx->PSSetShaderResources(10,3,sr);
            ctx->PSSetShader(ps,nullptr,0);
            ctx->Draw(3,0);
            return copy(dest);
        };
        auto mark=[](Color c){
            return (c[0]==255&&c[1]==196&&c[2]==64)||(c[0]==133&&c[1]==222&&c[2]==255)||
                   (c[0]==23&&c[1]==212&&c[2]==117);
        };
        ctx->Draw(3,0);
        auto reference=copy(dest);
        const int region=selected[239];
        if(std::none_of(reference.begin()+32*W,reference.end(),mark))fail("missing reference label");
        auto settled=scaledMap(resolved,composePS.Get(),0,0);
        const float phases[][2]={{0,0},{-.375f,.375f},{.375f,-.375f},{0,-.45f},{0,.45f}};
        for(auto& phase:phases){
            auto oldMap=scaledMap(h3surf,h3ps.Get(),phase[0],phase[1]);
            auto newMap=scaledMap(resolved,composePS.Get(),phase[0],phase[1]);
            auto base=scaledMap(opaque,baseline.Get(),phase[0],phase[1]);
            ++total[region];
            bool lost=std::none_of(oldMap.begin()+32*W,oldMap.end(),mark);
            drops[0][region]+=lost;
            if(phase[0]==0 && phase[1]==0)fixedDrops[region]+=lost;
            drops[1][region]+=std::none_of(newMap.begin()+32*W,newMap.end(),mark);
            for(int p=0;p<10*W;++p)for(int c=0;c<3;c++)
                peak[region]=std::max(peak[region],abs(int(newMap[p][c])-base[p][c]));
            for(int p=32*W;p<W*H;++p)if(newMap[p]!=settled[p]){
                ++wrong[region];break;
            }
        }
    };
    const std::vector<Point> home={{219,59,true}};
    for(int i=0;i<237;++i){
        selected=reinterpret_cast<const uint32_t*>(cases.data()+4096*i);
        unsigned area=selected[239];
        if(!(area==4 || (area>=75 && area<=83) || (area>=100 && area<=102)) || !wire[240*i])continue;
        bins=srv(1024,cases.data()+4096*i);
        ctx->PSSetShaderResources(5,1,bins.GetAddressOf());
        run("native",home,true,true,0,0,true,false,true);
    }
    for(int i=0;i<areas;++i)if(total[i])
        printf("area %d %d %d %d %d %d %d\n",i,total[i],drops[0][i],drops[1][i],wrong[i],peak[i],fixedDrops[i]);
}
