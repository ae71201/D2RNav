// Standalone D3D12 replay. PSOs share an adapter, command queue and inputs,
// but have separate UAVs so A/B ordering cannot cross-contaminate the cache.
#define NOMINMAX
#include <windows.h>
#include <d3d12.h>
#include <dxgi1_4.h>
#include <wrl/client.h>
#include <algorithm>
#include <array>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <vector>
using namespace std;
using Microsoft::WRL::ComPtr;
using Resource = ComPtr<ID3D12Resource>;
using Vec = array<float,4>;
void check(HRESULT hr) {
    if (FAILED(hr)) {
        cerr << "HRESULT " << hex << hr << endl;
        throw runtime_error("D3D12 failure");
    }
}
struct Stage {
    ComPtr<ID3D12PipelineState> pso;
    Resource counts, bins;
};
int wmain(int argc,wchar_t** argv) try {
    if(argc!=5) throw runtime_error("expected stock, baseline or -, candidate, vendor ID");
    ComPtr<IDXGIFactory4> factory;
    check(CreateDXGIFactory1(IID_PPV_ARGS(&factory)));
    ComPtr<IDXGIAdapter1> adapter;
    DXGI_ADAPTER_DESC1 adapterInfo{};
    const auto vendor=stoul(argv[4],nullptr,0);
    for(UINT i=0;;i++){
        auto hr=factory->EnumAdapters1(i,adapter.ReleaseAndGetAddressOf());
        if(hr==DXGI_ERROR_NOT_FOUND)throw runtime_error("required adapter unavailable");
        check(hr);
        check(adapter->GetDesc1(&adapterInfo));
        if(!(adapterInfo.Flags & DXGI_ADAPTER_FLAG_SOFTWARE) && adapterInfo.VendorId==vendor)break;
    }
    char gpu[512]={};
    WideCharToMultiByte(CP_UTF8,0,adapterInfo.Description,-1,gpu,sizeof(gpu),nullptr,nullptr);
    cerr<<"Using "<<gpu<<" vendor "<<adapterInfo.VendorId<<" device "<<adapterInfo.DeviceId<<endl;
    cout << gpu << endl;
    ComPtr<ID3D12Device> dev;
    check(D3D12CreateDevice(adapter.Get(),D3D_FEATURE_LEVEL_11_0,IID_PPV_ARGS(&dev)));
    D3D12_COMMAND_QUEUE_DESC qd={};
    ComPtr<ID3D12CommandQueue> queue;
    check(dev->CreateCommandQueue(&qd,IID_PPV_ARGS(&queue)));
    ComPtr<ID3D12CommandAllocator> allocator;
    check(dev->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT,IID_PPV_ARGS(&allocator)));
    ComPtr<ID3D12GraphicsCommandList> cmd;
    check(dev->CreateCommandList(0,D3D12_COMMAND_LIST_TYPE_DIRECT,allocator.Get(),nullptr,IID_PPV_ARGS(&cmd)));
    check(cmd->Close());
    D3D12_DESCRIPTOR_RANGE ranges[]={{D3D12_DESCRIPTOR_RANGE_TYPE_SRV,1,5,0,0},
        {D3D12_DESCRIPTOR_RANGE_TYPE_SRV,1,8,0,1},{D3D12_DESCRIPTOR_RANGE_TYPE_UAV,2,0,0,2}};
    D3D12_ROOT_PARAMETER p[3]={};
    p[0].ParameterType=p[1].ParameterType=D3D12_ROOT_PARAMETER_TYPE_CBV;
    p[0].Descriptor.ShaderRegister=3;
    p[1].Descriptor.ShaderRegister=12;
    p[2].ParameterType=D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
    p[2].DescriptorTable={3,ranges};
    D3D12_ROOT_SIGNATURE_DESC rs={3,p};
    ComPtr<ID3DBlob> blob,errors;
    check(D3D12SerializeRootSignature(&rs,D3D_ROOT_SIGNATURE_VERSION_1,&blob,&errors));
    ComPtr<ID3D12RootSignature> root;
    check(dev->CreateRootSignature(0,blob->GetBufferPointer(),blob->GetBufferSize(),IID_PPV_ARGS(&root)));
    auto buffer=[&](UINT64 size,D3D12_HEAP_TYPE heap,D3D12_RESOURCE_STATES state){
        D3D12_HEAP_PROPERTIES hp={}; hp.Type=heap; hp.CreationNodeMask=hp.VisibleNodeMask=1;
        D3D12_RESOURCE_DESC rd={}; rd.Dimension=D3D12_RESOURCE_DIMENSION_BUFFER; rd.Width=size;
        rd.Height=rd.DepthOrArraySize=rd.MipLevels=rd.SampleDesc.Count=1; rd.Layout=D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
        if(heap==D3D12_HEAP_TYPE_DEFAULT)rd.Flags=D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS;
        Resource b;
        check(dev->CreateCommittedResource(&hp,D3D12_HEAP_FLAG_NONE,&rd,state,nullptr,IID_PPV_ARGS(&b)));
        return b;
    };
    constexpr unsigned maxCells=30*8*17*4, limit=2*maxCells, countBytes=limit*4, binBytes=limit*1024;
    constexpr auto dest=D3D12_RESOURCE_STATE_COPY_DEST, src=D3D12_RESOURCE_STATE_COPY_SOURCE;
    constexpr auto uav=D3D12_RESOURCE_STATE_UNORDERED_ACCESS;
    Stage stages[3];
    for(int i=0;i<3;i++){
        if(wstring(argv[1+i])==L"-")continue;
        Stage& s=stages[i];
        ifstream in(argv[1+i],ios::binary);
        vector<char> bytes((istreambuf_iterator<char>(in)),{});
        if(bytes.empty())throw runtime_error("cannot read shader");
        D3D12_COMPUTE_PIPELINE_STATE_DESC pd={};
        pd.pRootSignature=root.Get(); pd.CS={bytes.data(),bytes.size()};
        filesystem::path cache=filesystem::path(argv[1+i]).filename();
        cache+="."+to_string(vendor)+".pso";
        ifstream disk(cache,ios::binary);
        vector<char> cacheBytes((istreambuf_iterator<char>(disk)),{}); disk.close();
        pd.CachedPSO={cacheBytes.empty()?nullptr:cacheBytes.data(),cacheBytes.size()};
        if(cacheBytes.empty()||FAILED(dev->CreateComputePipelineState(&pd,IID_PPV_ARGS(&s.pso)))){
            pd.CachedPSO={};
            check(dev->CreateComputePipelineState(&pd,IID_PPV_ARGS(&s.pso)));
            ComPtr<ID3DBlob> saved;
            if(SUCCEEDED(s.pso->GetCachedBlob(&saved)))
                ofstream(cache,ios::binary).write((char*)saved->GetBufferPointer(),saved->GetBufferSize());
        }
        s.counts=buffer(countBytes,D3D12_HEAP_TYPE_DEFAULT,dest);
        s.bins=buffer(binBytes,D3D12_HEAP_TYPE_DEFAULT,dest);
    }
    D3D12_RANGE empty={};
    auto upload=[&](UINT64 size,void** cpu){
        auto b=buffer(size,D3D12_HEAP_TYPE_UPLOAD,D3D12_RESOURCE_STATE_GENERIC_READ);
        check(b->Map(0,&empty,cpu)); memset(*cpu,0,size);
        return b;
    };
    float *cam,*depth;
    Vec* light;
    unsigned *layout,*zero;
    auto camera=upload(1024,(void**)&cam);
    auto bounds=upload(8*maxCells,(void**)&depth);
    auto params=upload(256,(void**)&layout);
    auto lamps=upload(3*2048*sizeof(Vec),(void**)&light);
    auto cleared=upload(binBytes,(void**)&zero);
    for(unsigned i=0;i<maxCells;i++){depth[2*i]=.2f;depth[2*i+1]=.8f;}
    fill(cam+12,cam+16,1.f);
    cam[9*4]=.70710678f;cam[9*4+2]=-.70710678f;
    cam[10*4]=cam[10*4+2]=.35355339f;cam[10*4+1]=-.8660254f;
    cam[11*4]=cam[11*4+2]=.61237244f;cam[11*4+1]=.5f;
    cam[13*4]=cam[14*4+1]=cam[17*4]=cam[18*4+1]=1;
    cam[37*4]=1;cam[37*4+1]=24;cam[37*4+3]=1;
    auto read=buffer(countBytes+binBytes+24,D3D12_HEAP_TYPE_READBACK,dest);
    D3D12_DESCRIPTOR_HEAP_DESC hd={D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV,4,D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE};
    ComPtr<ID3D12DescriptorHeap> heap; check(dev->CreateDescriptorHeap(&hd,IID_PPV_ARGS(&heap)));
    auto descriptor=[&](int i){
        auto h=heap->GetCPUDescriptorHandleForHeapStart();
        h.ptr+=i*dev->GetDescriptorHandleIncrementSize(hd.Type);return h;
    };
    D3D12_QUERY_HEAP_DESC qh={D3D12_QUERY_HEAP_TYPE_TIMESTAMP,3,0};
    ComPtr<ID3D12QueryHeap> times; check(dev->CreateQueryHeap(&qh,IID_PPV_ARGS(&times)));
    UINT64 freq;check(queue->GetTimestampFrequency(&freq));
    ComPtr<ID3D12Fence> fence;check(dev->CreateFence(0,D3D12_FENCE_FLAG_NONE,IID_PPV_ARGS(&fence)));
    UINT64 serial=0; HANDLE done=CreateEvent(nullptr,FALSE,FALSE,nullptr);
    if(!done)throw runtime_error("cannot create fence event");
    auto transition=[&](Resource& b,D3D12_RESOURCE_STATES from,D3D12_RESOURCE_STATES to){
        D3D12_RESOURCE_BARRIER r={}; r.Type=D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
        r.Transition={b.Get(),D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES,from,to};
        cmd->ResourceBarrier(1,&r);
    };
    cout.precision(12);
    string line;
    while(getline(cin,line)){
        istringstream ss(line);
        int verify,reverse,reset,reps,ordinary; unsigned gx,gy;
        float ox,oz;
        if(!(ss>>verify>>gx>>gy>>reverse>>reset>>reps>>ordinary>>ox>>oz)||gx<1||gy<1||gx>30||gy>17||
           ordinary<0||ordinary>250||reps<1||reps>64) throw runtime_error("invalid sample");
        const unsigned width=gx*8, height=gy*4, n=2*width*height;
        layout[0]=layout[5]=width; layout[1]=height;
        cam[48]=ox;cam[50]=oz;
        int count=0;
        auto add=[&](Vec pos,float radius) {
            if(count>=2046)throw runtime_error("too many lights");
            light[count*3]=pos;light[count*3+1]={0,0,0,radius};light[count*3+2]={};count++;
        };
        for(int i=0;i<ordinary;i++){
            add({float((i*47+45)%113)/45-1.1f,float((i*13+14)%107)/45-1.1f,-9.f-(i%7),0},
                ordinary>=216?30.f:.25f+.19f*(i%12));
        }
        float x,z,r;
        while(ss>>x>>z>>r){
            float dx=x-ox,dz=z-oz;
            add({.70710678f*(dx-dz),.35355339f*(dx+dz),.61237244f*(dx+dz),0},r);
        }
        fill_n(light+count*3,4,Vec{});
        vector<unsigned> expected;
        for(int k=verify?0:1;k<3;k++){
            const int index=k&&reverse?3-k:k;
            Stage& s=stages[index];
            if(!s.pso)continue;
            // The unmodified native shader only sees the ordinary prefix.
            layout[9]=index?count:ordinary;
            D3D12_SHADER_RESOURCE_VIEW_DESC sd={};
            sd.ViewDimension=D3D12_SRV_DIMENSION_BUFFER;
            sd.Shader4ComponentMapping=D3D12_DEFAULT_SHADER_4_COMPONENT_MAPPING;
            sd.Buffer.NumElements=n/2;sd.Buffer.StructureByteStride=8;
            dev->CreateShaderResourceView(bounds.Get(),&sd,descriptor(0));
            sd.Format=DXGI_FORMAT_R32G32B32A32_FLOAT;sd.Buffer.StructureByteStride=0;
            sd.Buffer.NumElements=layout[9]*3+4;
            dev->CreateShaderResourceView(lamps.Get(),&sd,descriptor(1));
            D3D12_UNORDERED_ACCESS_VIEW_DESC ud={};ud.ViewDimension=D3D12_UAV_DIMENSION_BUFFER;
            ud.Buffer.NumElements=n;ud.Buffer.StructureByteStride=4;
            dev->CreateUnorderedAccessView(s.counts.Get(),nullptr,&ud,descriptor(2));
            ud.Buffer.StructureByteStride=1024;
            dev->CreateUnorderedAccessView(s.bins.Get(),nullptr,&ud,descriptor(3));
            check(allocator->Reset());check(cmd->Reset(allocator.Get(),s.pso.Get()));
            cmd->CopyBufferRegion(s.counts.Get(),0,cleared.Get(),0,n*4);
            if(reset)cmd->CopyBufferRegion(s.bins.Get(),0,cleared.Get(),0,n*1024);
            transition(s.counts,dest,uav);transition(s.bins,dest,uav);
            ID3D12DescriptorHeap* heaps[]={heap.Get()};cmd->SetDescriptorHeaps(1,heaps);
            cmd->SetComputeRootSignature(root.Get());
            cmd->SetComputeRootConstantBufferView(0,camera->GetGPUVirtualAddress());
            cmd->SetComputeRootConstantBufferView(1,params->GetGPUVirtualAddress());
            cmd->SetComputeRootDescriptorTable(2,heap->GetGPUDescriptorHandleForHeapStart());
            // Only dispatch and its UAV dependency fall inside each timestamp pair.
            auto tick=[&](UINT id){cmd->EndQuery(times.Get(),D3D12_QUERY_TYPE_TIMESTAMP,id);};
            tick(0);
            for(int i=0;i<reps;i++){
                cmd->Dispatch(gx,gy,1);
                D3D12_RESOURCE_BARRIER sync={};sync.Type=D3D12_RESOURCE_BARRIER_TYPE_UAV;
                cmd->ResourceBarrier(1,&sync);
                if(!i)tick(1);
            }
            tick(2);cmd->ResolveQueryData(times.Get(),D3D12_QUERY_TYPE_TIMESTAMP,0,3,read.Get(),0);
            transition(s.bins,uav,src);transition(s.counts,uav,src);
            cmd->CopyBufferRegion(read.Get(),24,s.counts.Get(),0,verify?n*4:4);
            cmd->CopyBufferRegion(read.Get(),24+countBytes,s.bins.Get(),0,verify?n*1024:1024);
            transition(s.bins,src,dest);transition(s.counts,src,dest);
            check(cmd->Close());ID3D12CommandList* lists[]={cmd.Get()};queue->ExecuteCommandLists(1,lists);
            check(queue->Signal(fence.Get(),++serial));check(fence->SetEventOnCompletion(serial,done));
            if(WaitForSingleObject(done,30000)!=WAIT_OBJECT_0)throw runtime_error("GPU timeout");
            check(dev->GetDeviceRemovedReason());
            D3D12_RANGE range={0,24+countBytes+(verify?n*1024:1024)};
            UINT64* ts;check(read->Map(0,&range,(void**)&ts));
            auto* counts=(unsigned*)(ts+3);auto* bins=counts+limit;
            double first=(ts[1]-ts[0])*1e6/freq,hot=reps>1?(ts[2]-ts[1])*1e6/freq/(reps-1):0;
            if(verify){
                vector<unsigned> cells;
                unsigned total=0,peak=0,populated=0;
                for(unsigned j=0;j<n;j++){
                    unsigned v=counts[j],used=(v&63)+((v>>6)&1023)+((v>>16)&255)+(v>>24);
                    if(used>256)throw runtime_error("native bin overflow");
                    total+=used;peak=max(peak,used);populated+=used!=0;
                    cells.push_back(v);
                    cells.insert(cells.end(),bins+256*j,bins+256*j+used);
                }
                if(!index){
                    expected=move(cells);
                    cout<<"light "<<total<<" "<<peak<<" "<<populated;
                }else if(expected!=cells){
                    cerr<<"grid "<<gx<<"x"<<gy<<" lights "<<ordinary<<" shader "<<index<<endl;
                    throw runtime_error("occupied light bins differ");
                }
            }else {
                if(ts[1]<ts[0]||ts[2]<ts[1])throw runtime_error("non-monotonic timestamp");
                cout<<index<<" "<<first<<" "<<hot<<" ";
                for(int j=216;j<256;++j)cout<<bins[j]<<" ";
            }
            read->Unmap(0,&empty);
        }
        cout<<endl;
    }
    CloseHandle(done);
    return 0;
} catch(const exception& e){cerr<<e.what()<<endl;return 1;}
