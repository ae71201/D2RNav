auto render=[&](Surface& source, ID3D11PixelShader* ps) {
            sr[0]=sr[2]=source.srv.Get();
            ctx->PSSetShaderResources(10,3,sr);
            ctx->PSSetShader(ps,nullptr,0);
            ctx->Draw(3,0);
            return copy(dest);
        };
        // Exercise scene->UI scaling through a real bilinear texture read.
        ctx->OMSetRenderTargets(1,expanded.rtv.GetAddressOf(),nullptr);
        float shift[4]{};
        ctx->UpdateSubresource(offsetCB.Get(),0,nullptr,shift,0,0);
        ctx->PSSetConstantBuffers(5,1,offsetCB.GetAddressOf());
        ctx->PSSetShader(scalePS.Get(),nullptr,0);
        ctx->PSSetShaderResources(10,1,resolved.srv.GetAddressOf());
        ctx->Draw(3,0);
        ctx->OMSetRenderTargets(1,dest.rtv.GetAddressOf(),nullptr);
        auto actual=render(expanded,composePS.Get());
        auto rowErrors=[&](Surface& source,int width) {
            D3D11_BOX row{0,0,0,UINT(width),1,1};
            ctx->CopySubresourceRegion(lineBuffer.Get(),0,0,0,0,source.tex.Get(),0,&row);
            D3D11_MAPPED_SUBRESOURCE pixels{};
            check(ctx->Map(lineBuffer.Get(),0,D3D11_MAP_READ,0,&pixels),"map row");
            auto data=static_cast<Color*>(pixels.pData);
            int errors=0;
            for(int i=0;i<240;++i){
                if(i>=48 && !(wire[frame*240+24+(i-48)/24])) continue;
                auto p=data[width*(99+6*col(i))/1920];
                if((p[0]>p[2])!=bool(wire[frame*240+i]))++errors;
            }
            ctx->Unmap(lineBuffer.Get(),0);
            return errors;
        };
        bool guiding=wire[frame*240]!=0;
        int bad0=guiding?rowErrors(resolved,sw):0;
        int bad1=guiding?rowErrors(expanded,W):0;
        // Independent reference for the same viewport: replace only the
        // packet by the CPU-encoded coordinates and disable tile rejection.
        std::vector<Color> row(W);
        if(guiding){
            for(int i=0;i<240;++i){
                // Fill the entire logical cell. A sample on an exact texel
                // boundary can round either way after shader compilation.
                int lo=(2*W*(96+6*col(i))+1919)/3840;
                int hi=(2*W*(102+6*col(i))+1919)/3840;
                for(int x=lo;x<hi;++x)
                    row[x]=wire[frame*240+i]?Color{140,50,1,0}:Color{1,50,140,0};
            }
        }
        D3D11_BOX top{0,0,0,UINT(W),1,1};
        ctx->UpdateSubresource(expanded.tex.Get(),0,&top,row.data(),W*4,0);
        auto ideal=render(expanded,noedge.Get());
        auto mark=[](Color c) {
            return (c[0]==255&&c[1]==196&&c[2]==64)||(c[0]==133&&c[1]==222&&c[2]==255)||
                   (c[0]==23&&c[1]==212&&c[2]==117);
        };
        int ink=0, oracle=0, differs=0, edgeLeak=0;
        const int clip=std::max(14,int(.01f*H));
        for(int i=0;i<W*H;++i){
            if(i<W*clip) {
                // Saturated wire colours on a deliberately neutral test scene.
                if(abs(int(actual[i][0])-int(actual[i][2]))>90)++edgeLeak;
                continue;
            }
            ink+=mark(actual[i]);oracle+=mark(ideal[i]);differs+=actual[i]!=ideal[i];
        }
        printf("case %d %s %d %d %d %d %d %d %d\n",frame+1,label,int(expectDot),bad0,bad1,ink,oracle,differs,edgeLeak);
        if(!intel && frame==79 && !strcmp(label,"center")){
            std::string key=std::to_string(W)+"x"+std::to_string(H)+"_"+std::to_string(sw)+"x"+std::to_string(sh);
            std::ofstream img("resolutions/"+key+".rgba",std::ios::binary);
            img.write((char*)actual.data(),actual.size()*sizeof(Color));
        }
    };
    std::vector<Point> home={{219,59,true}};
    for(int lv : {4,76,78,80,81,83,100,101,102,73}){
        frame=lv-1;
        bins=srv(1024,cases.data()+frame*4096);
        ctx->PSSetShaderResources(5,1,bins.GetAddressOf());
        run("center",home,true,lv!=73,0,0,true,false,true);
        if(lv==80){
            run("left",home,true,true,0,0,true,true,false);
            run("right",home,true,true,0,0,true,false,false);
            run("closed",home,false,false,0,0,true,false,true);
        }
    }
}
