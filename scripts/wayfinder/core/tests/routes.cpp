// Direct-camera D3D12 replay. One persistent set of bins per process.
// Upload independent input slots in batches, preserving the order of all UAV writes.
#define NOMINMAX
#include <windows.h>
#include <d3d12.h>
#include <dxgi1_4.h>
#include <wrl/client.h>
#include <array>
#include <fstream>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <vector>

using Microsoft::WRL::ComPtr;
using namespace std;
using Resource=ComPtr<ID3D12Resource>;
using Vec=array<float,4>;
void check(HRESULT hr){
    if(FAILED(hr)){cerr<<"HRESULT "<<hex<<hr<<endl;throw runtime_error("D3D12 replay failed");}
}
int wmain(int argc,wchar_t** argv) try {
    if(argc!=4)throw runtime_error("expected DXIL, output and adapter index");
    ComPtr<IDXGIFactory4> factory;
    ComPtr<IDXGIAdapter1> adapter;
    check(CreateDXGIFactory1(IID_PPV_ARGS(&factory)));
    check(factory->EnumAdapters1(stoul(argv[3]),&adapter));
    DXGI_ADAPTER_DESC1 gpu{};
    check(adapter->GetDesc1(&gpu));
    wcerr<<gpu.Description<<endl;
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
    ComPtr<ID3DBlob> blob,error;
    check(D3D12SerializeRootSignature(&rs,D3D_ROOT_SIGNATURE_VERSION_1,&blob,&error));
    ComPtr<ID3D12RootSignature> root;
    check(dev->CreateRootSignature(0,blob->GetBufferPointer(),blob->GetBufferSize(),IID_PPV_ARGS(&root)));
    ifstream input(argv[1],ios::binary);
    vector<char> code((istreambuf_iterator<char>(input)),{});
    if(code.empty())throw runtime_error("missing shader");
    D3D12_COMPUTE_PIPELINE_STATE_DESC pd={};
    pd.pRootSignature=root.Get();pd.CS={code.data(),code.size()};
    ComPtr<ID3D12PipelineState> pso;
    check(dev->CreateComputePipelineState(&pd,IID_PPV_ARGS(&pso)));
    constexpr auto dest=D3D12_RESOURCE_STATE_COPY_DEST,src=D3D12_RESOURCE_STATE_COPY_SOURCE;
    constexpr auto uav=D3D12_RESOURCE_STATE_UNORDERED_ACCESS;
    auto buffer=[&](size_t bytes,D3D12_HEAP_TYPE type,D3D12_RESOURCE_STATES state){
        D3D12_HEAP_PROPERTIES hp={};hp.Type=type;hp.CreationNodeMask=hp.VisibleNodeMask=1;
        D3D12_RESOURCE_DESC rd={};rd.Dimension=D3D12_RESOURCE_DIMENSION_BUFFER;rd.Width=bytes;
        rd.Height=rd.DepthOrArraySize=rd.MipLevels=rd.SampleDesc.Count=1;rd.Layout=D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
        if(type==D3D12_HEAP_TYPE_DEFAULT)rd.Flags=D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS;
        Resource b;
        check(dev->CreateCommittedResource(&hp,D3D12_HEAP_FLAG_NONE,&rd,state,nullptr,IID_PPV_ARGS(&b)));
        return b;
    };
    // Depth bounds, zeroes, then per-dispatch camera, b12 and lights.
    constexpr unsigned N=1024,batch=128,lights=2048*3+4,slot=1280+16*(lights+12);
    constexpr unsigned sample=4096,zero=N*1024;
    static_assert(slot%256==0);
    auto upload=buffer(zero+batch*slot,D3D12_HEAP_TYPE_UPLOAD,D3D12_RESOURCE_STATE_GENERIC_READ);
    auto counts=buffer(N*4,D3D12_HEAP_TYPE_DEFAULT,dest);
    auto bins=buffer(zero,D3D12_HEAP_TYPE_DEFAULT,dest);
    auto result=buffer(batch*sample,D3D12_HEAP_TYPE_READBACK,dest);
    D3D12_RANGE empty={};
    unsigned char* data;
    check(upload->Map(0,&empty,(void**)&data));
    memset(data,0,zero+batch*slot);
    D3D12_DESCRIPTOR_HEAP_DESC hd={D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV,4*batch,D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE};
    ComPtr<ID3D12DescriptorHeap> heap;
    check(dev->CreateDescriptorHeap(&hd,IID_PPV_ARGS(&heap)));
    const UINT stride=dev->GetDescriptorHandleIncrementSize(hd.Type);
    auto descriptor=[&](unsigned i){
        auto h=heap->GetCPUDescriptorHandleForHeapStart();h.ptr+=i*stride;return h;
    };
    for(unsigned i=0;i<batch;i++){
        D3D12_SHADER_RESOURCE_VIEW_DESC sd={};
        sd.ViewDimension=D3D12_SRV_DIMENSION_BUFFER;sd.Shader4ComponentMapping=D3D12_DEFAULT_SHADER_4_COMPONENT_MAPPING;
        sd.Buffer.NumElements=N/2;sd.Buffer.StructureByteStride=8;
        dev->CreateShaderResourceView(upload.Get(),&sd,descriptor(4*i));
        sd.Format=DXGI_FORMAT_R32G32B32A32_FLOAT;sd.Buffer.StructureByteStride=0;
        sd.Buffer.FirstElement=(zero+i*slot+1280)/16;sd.Buffer.NumElements=lights;
        dev->CreateShaderResourceView(upload.Get(),&sd,descriptor(4*i+1));
        D3D12_UNORDERED_ACCESS_VIEW_DESC ud={};ud.ViewDimension=D3D12_UAV_DIMENSION_BUFFER;
        ud.Buffer.NumElements=N;ud.Buffer.StructureByteStride=4;
        dev->CreateUnorderedAccessView(counts.Get(),nullptr,&ud,descriptor(4*i+2));
        ud.Buffer.StructureByteStride=1024;
        dev->CreateUnorderedAccessView(bins.Get(),nullptr,&ud,descriptor(4*i+3));
    }
    ComPtr<ID3D12Fence> fence;
    check(dev->CreateFence(0,D3D12_FENCE_FLAG_NONE,IID_PPV_ARGS(&fence)));
    UINT64 serial=0;HANDLE done=CreateEvent(nullptr,FALSE,FALSE,nullptr);
    if(!done)throw runtime_error("fence event");
    auto transition=[&](Resource& b,D3D12_RESOURCE_STATES a,D3D12_RESOURCE_STATES z){
        D3D12_RESOURCE_BARRIER r={};r.Type=D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
        r.Transition={b.Get(),D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES,a,z};
        cmd->ResourceBarrier(1,&r);
    };
    ofstream out(argv[2],ios::binary);
    out.exceptions(ios::badbit|ios::failbit);
    string line;
    while(cin.peek()!=EOF){
        check(allocator->Reset());check(cmd->Reset(allocator.Get(),pso.Get()));
        ID3D12DescriptorHeap* heaps[]={heap.Get()};
        cmd->SetDescriptorHeaps(1,heaps);cmd->SetComputeRootSignature(root.Get());
        unsigned i=0;
        for(;i<batch&&getline(cin,line);i++){
            istringstream ss(line);
            int reset,reps;float ox,oz,eye;
            if(!(ss>>reset>>reps>>ox>>oz>>eye)||reps!=1)throw runtime_error("invalid sample");
            unsigned offset=zero+i*slot;
            auto cam=(float*)(data+offset);
            auto layout=(unsigned*)(data+offset+1024);
            auto lamp=(Vec*)(data+offset+1280);
            float x,z,r;unsigned n=0;
            while(ss>>x>>z>>r){
                if(n>=2048||r<0)throw runtime_error("invalid light");
                const float dx=x-ox,dz=z-oz;
                lamp[n*3]={.70710678f*(dx-dz),.35355339f*(dx+dz),.61237244f*(dx+dz)-2*eye,0};
                lamp[n*3+1]={0,0,0,r};n++;
            }
            cam[36]=.70710678f;cam[38]=-.70710678f;
            cam[40]=cam[42]=.35355339f;cam[41]=-.8660254f;
            cam[44]=cam[46]=.61237244f;cam[45]=.5f;
            cam[48]=ox+1.22474488f*eye;cam[49]=eye;cam[50]=oz+1.22474488f*eye;
            cam[6]=1.f/1920;cam[7]=1.f/1080;
            cam[84]=28.8f/1920;cam[92]=-28.8f/1920;cam[85]=cam[93]=-14.4f/1080;
            layout[0]=layout[5]=32;layout[1]=16;layout[9]=n;
            cmd->CopyBufferRegion(counts.Get(),0,upload.Get(),0,N*4);
            // 1 resets a game, 0 simulates loss of the primary bin, -1 keeps history.
            if(reset>=0)cmd->CopyBufferRegion(bins.Get(),0,upload.Get(),0,reset?zero:1024);
            transition(counts,dest,uav);transition(bins,dest,uav);
            cmd->SetComputeRootConstantBufferView(0,upload->GetGPUVirtualAddress()+offset);
            cmd->SetComputeRootConstantBufferView(1,upload->GetGPUVirtualAddress()+offset+1024);
            auto handle=heap->GetGPUDescriptorHandleForHeapStart();handle.ptr+=4*i*stride;
            cmd->SetComputeRootDescriptorTable(2,handle);
            cmd->Dispatch(4,4,1);
            transition(bins,uav,src);transition(counts,uav,dest);
            cmd->CopyBufferRegion(result.Get(),i*sample,bins.Get(),0,sample);
            transition(bins,src,dest);
        }
        check(cmd->Close());ID3D12CommandList* lists[]={cmd.Get()};queue->ExecuteCommandLists(1,lists);
        check(queue->Signal(fence.Get(),++serial));check(fence->SetEventOnCompletion(serial,done));
        if(WaitForSingleObject(done,30000)!=WAIT_OBJECT_0)throw runtime_error("GPU timeout");
        check(dev->GetDeviceRemovedReason());
        D3D12_RANGE read={0,i*sample};
        char* bytes;
        check(result->Map(0,&read,(void**)&bytes));
        out.write(bytes,i*sample);
        result->Unmap(0,&empty);
    }
    CloseHandle(done);
    return 0;
}catch(const exception& e){cerr<<e.what()<<endl;return 1;}
