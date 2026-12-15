// Extend the existing SHAD probe, keeping its inventory, descriptor layout and
// graphics checks unchanged. Compile this translation unit only for --gpu.
#define main pso_probe_main
#include "../scripts/wayfinder/compat/pso/probe.cpp"
#undef main

using Resource = ComPtr<ID3D12Resource>;
using Vec = std::array<float, 4>;

static void replay(UINT adapterId) {
    ComPtr<IDXGIFactory4> factory;
    check(CreateDXGIFactory1(IID_PPV_ARGS(&factory)));
    ComPtr<IDXGIAdapter1> adapter;
    check(factory->EnumAdapters1(adapterId, &adapter));
    Device owner(adapter.Get());
    auto dev = owner.device;
    Shader cs;
    auto root = owner.root(cs);
    D3D12_COMPUTE_PIPELINE_STATE_DESC pd{};
    pd.pRootSignature = root.Get();
    pd.CS = cs.view();
    ComPtr<ID3D12PipelineState> pso;
    check(dev->CreateComputePipelineState(&pd, IID_PPV_ARGS(&pso)));

    ComPtr<ID3D12CommandQueue> queue;
    D3D12_COMMAND_QUEUE_DESC qd{};
    check(dev->CreateCommandQueue(&qd, IID_PPV_ARGS(&queue)));
    ComPtr<ID3D12CommandAllocator> alloc;
    check(dev->CreateCommandAllocator(qd.Type, IID_PPV_ARGS(&alloc)));
    ComPtr<ID3D12GraphicsCommandList> cmd;
    check(dev->CreateCommandList(0, qd.Type, alloc.Get(), pso.Get(), IID_PPV_ARGS(&cmd)));
    check(cmd->Close());
    ComPtr<ID3D12Fence> fence;
    check(dev->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&fence)));
    HANDLE done = CreateEventW(nullptr, FALSE, FALSE, nullptr);
    if (!done) throw std::runtime_error("cannot create replay fence event");

    constexpr auto dest = D3D12_RESOURCE_STATE_COPY_DEST, src = D3D12_RESOURCE_STATE_COPY_SOURCE;
    constexpr auto uav = D3D12_RESOURCE_STATE_UNORDERED_ACCESS;
    auto buffer = [&](UINT size, D3D12_HEAP_TYPE heap, D3D12_RESOURCE_STATES state) {
        D3D12_HEAP_PROPERTIES hp{};
        hp.Type = heap;
        hp.CreationNodeMask = hp.VisibleNodeMask = 1;
        D3D12_RESOURCE_DESC rd{};
        rd.Dimension = D3D12_RESOURCE_DIMENSION_BUFFER;
        rd.Width = size;
        rd.Height = rd.DepthOrArraySize = rd.MipLevels = rd.SampleDesc.Count = 1;
        rd.Layout = D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
        if (heap == D3D12_HEAP_TYPE_DEFAULT) rd.Flags = D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS;
        Resource resource;
        check(dev->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_NONE, &rd, state, nullptr,
                                           IID_PPV_ARGS(&resource)));
        return resource;
    };
    // 4 x 4 groups of 8 x 4 cells with two depth bins per cell.
    constexpr UINT cells = 32 * 16, n = cells * 2, bytes = n * 1024, maxLights = 512;
    auto counts = buffer(n * 4, D3D12_HEAP_TYPE_DEFAULT, dest);
    auto bins = buffer(bytes, D3D12_HEAP_TYPE_DEFAULT, dest);
    auto upload = buffer(bytes + 1024, D3D12_HEAP_TYPE_UPLOAD, D3D12_RESOURCE_STATE_GENERIC_READ);
    auto lights = buffer(maxLights * 48, D3D12_HEAP_TYPE_UPLOAD, D3D12_RESOURCE_STATE_GENERIC_READ);
    auto output = buffer(4112, D3D12_HEAP_TYPE_READBACK, dest);
    D3D12_RANGE empty{};
    unsigned char* mapped;
    Vec* light;
    check(upload->Map(0, &empty, (void**)&mapped));
    check(lights->Map(0, &empty, (void**)&light));
    memset(mapped, 0, bytes + 1024);
    auto cam = reinterpret_cast<float*>(mapped + bytes);
    auto layout = reinterpret_cast<UINT*>(mapped + bytes + 768);
    cam[6] = 1.f / 1920; cam[7] = 1.f / 1080;
    cam[36] = .70710678f; cam[38] = -.70710678f;
    cam[40] = cam[42] = .35355339f; cam[41] = -.8660254f;
    cam[44] = cam[46] = .61237244f; cam[45] = .5f;
    cam[84] = 28.8f/1920; cam[92] = -28.8f/1920;
    cam[85] = cam[93] = -14.4f/1080;
    layout[0] = layout[5] = 32; layout[1] = 16;

    // Device::root orders the packaged SHAD masks as u0,u1,t5,t8,b3,b12.
    D3D12_DESCRIPTOR_HEAP_DESC hd{D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV,6,
                                  D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE};
    ComPtr<ID3D12DescriptorHeap> heap;
    check(dev->CreateDescriptorHeap(&hd, IID_PPV_ARGS(&heap)));
    auto cpu = [&](int index) {
        auto h = heap->GetCPUDescriptorHandleForHeapStart();
        h.ptr += index * dev->GetDescriptorHandleIncrementSize(hd.Type);
        return h;
    };
    D3D12_UNORDERED_ACCESS_VIEW_DESC ud{};
    ud.ViewDimension = D3D12_UAV_DIMENSION_BUFFER;
    ud.Buffer.NumElements = n;
    ud.Buffer.StructureByteStride = 4;
    dev->CreateUnorderedAccessView(counts.Get(), nullptr, &ud, cpu(0));
    ud.Buffer.StructureByteStride = 1024;
    dev->CreateUnorderedAccessView(bins.Get(), nullptr, &ud, cpu(1));
    D3D12_SHADER_RESOURCE_VIEW_DESC sd{};
    sd.ViewDimension = D3D12_SRV_DIMENSION_BUFFER;
    sd.Shader4ComponentMapping = D3D12_DEFAULT_SHADER_4_COMPONENT_MAPPING;
    sd.Buffer.NumElements = cells;
    sd.Buffer.StructureByteStride = 8;
    dev->CreateShaderResourceView(upload.Get(), &sd, cpu(2));
    sd.Format = DXGI_FORMAT_R32G32B32A32_FLOAT;
    sd.Buffer.StructureByteStride = 0;
    D3D12_CONSTANT_BUFFER_VIEW_DESC cb{upload->GetGPUVirtualAddress()+bytes,768};
    dev->CreateConstantBufferView(&cb,cpu(4));
    cb = {cb.BufferLocation+768,256};
    dev->CreateConstantBufferView(&cb,cpu(5));
    auto transition = [&](Resource& r, D3D12_RESOURCE_STATES from, D3D12_RESOURCE_STATES to) {
        D3D12_RESOURCE_BARRIER barrier{};
        barrier.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
        barrier.Transition = {r.Get(),D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES,from,to};
        cmd->ResourceBarrier(1,&barrier);
    };

    const auto frames = number();
    for (UINT frame=0; frame<frames; ++frame) {
        const auto reset = number(), size = number();
        if (size > maxLights-2 || (!frame && !reset)) throw std::runtime_error("invalid fixture");
        float eye[3];
        read(eye,sizeof eye);
        cam[48] = eye[0]+1.22474488f*eye[2]; cam[49] = eye[2]; cam[50] = eye[1]+1.22474488f*eye[2];
        layout[9] = size;
        for (UINT i=0; i<size; ++i) {
            float xyz[3];
            read(xyz,sizeof xyz);
            float dx=xyz[0]-eye[0], dz=xyz[1]-eye[1];
            light[3*i] = {.70710678f*(dx-dz),.35355339f*(dx+dz),.61237244f*(dx+dz)-2*eye[2],0};
            light[3*i+1] = {0,0,0,xyz[2]};
            light[3*i+2] = {};
        }
        std::fill_n(light+size*3,4,Vec{});
        sd.Buffer.NumElements = size*3+4;
        dev->CreateShaderResourceView(lights.Get(),&sd,cpu(3));
        check(alloc->Reset());
        check(cmd->Reset(alloc.Get(),pso.Get()));
        cmd->CopyBufferRegion(counts.Get(),0,upload.Get(),0,n*4);
        if (reset) cmd->CopyBufferRegion(bins.Get(),0,upload.Get(),0,bytes);
        transition(counts,dest,uav); transition(bins,dest,uav);
        ID3D12DescriptorHeap* heaps[] = {heap.Get()};
        cmd->SetDescriptorHeaps(1,heaps);
        cmd->SetComputeRootSignature(root.Get());
        cmd->SetComputeRootDescriptorTable(0,heap->GetGPUDescriptorHandleForHeapStart());
        cmd->Dispatch(4,4,1);
        transition(counts,uav,src); transition(bins,uav,src);
        cmd->CopyBufferRegion(output.Get(),0,counts.Get(),0,16);
        cmd->CopyBufferRegion(output.Get(),16,bins.Get(),0,4096);
        transition(counts,src,dest); transition(bins,src,dest);
        check(cmd->Close());
        ID3D12CommandList* lists[] = {cmd.Get()};
        queue->ExecuteCommandLists(1,lists);
        check(queue->Signal(fence.Get(),frame+1));
        check(fence->SetEventOnCompletion(frame+1,done));
        if (WaitForSingleObject(done,30000)!=WAIT_OBJECT_0) throw std::runtime_error("GPU timeout");
        check(dev->GetDeviceRemovedReason());
        char* data;
        D3D12_RANGE range{0,4112};
        check(output->Map(0,&range,(void**)&data));
        std::cout.write(data,4112);
        output->Unmap(0,&empty);
    }
    CloseHandle(done);
}

int main(int argc, char** argv) try {
    if (argc!=3 || std::strcmp(argv[1],"--replay")) return pso_probe_main(argc,argv);
    _setmode(_fileno(stdin),_O_BINARY);
    _setmode(_fileno(stdout),_O_BINARY);
    replay(std::stoul(argv[2]));
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
