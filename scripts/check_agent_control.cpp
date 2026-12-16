// CPU-only gate and Windows telemetry probe. Use only a temporary build directory.
#include "scene/isla_vista/agent_control.hpp"
#include "scene/isla_vista/agent_monitor.hpp"
#include <iostream>
int wmain(int argc,wchar_t** argv) {
    if (argc!=2) return 2;
    using namespace aether::isla_vista;
    std::filesystem::path build(argv[1]);
    if (build.filename()!=L"test-gate") return 3;
    auto& c=agentControl;
    c.start(build);
    std::vector<Worker> previous;
    std::string cmd;
    while (std::getline(std::cin,cmd)) {
        if (cmd=="on" || cmd=="off") c.toggle(cmd=="on");
        if (cmd=="park" || cmd=="wake") c.setParked(cmd=="park");
        if (cmd=="lock") c.acquire();
        if (cmd=="release") c.release();
        if (cmd=="quit") break;
        if (cmd=="status") {
            auto report=collectAgents(build,{},previous);
            previous=report.workers;
            std::cout << "workers=" << previous.size() << " waiting=" << report.waiting.size()
                      << " occupied=" << report.occupied << " incomplete=" << report.incomplete;
            for (auto& w : previous) std::cout << " [" << w.name << " " << w.pid << "]";
            std::cout << std::endl;
            continue;
        }
        if (cmd=="memory") {
            D3DKMT_ENUMADAPTERS adapters{};
            if (D3DKMTEnumAdapters(&adapters)!=0) return 4;
            unsigned readable=0;
            for (unsigned i=0;i<adapters.NumAdapters;++i) {
                LocalMemory m(adapters.Adapters[i].AdapterLuid);
                auto self=m.read(nullptr);
                if (self) ++readable;
                D3DKMT_CLOSEADAPTER close{adapters.Adapters[i].hAdapter};
                (void)D3DKMTCloseAdapter(&close);
            }
            std::cout << "readable=" << readable << "/" << adapters.NumAdapters << std::endl;
            continue;
        }
        std::cout << c.enabled << " " << c.parked << " " << (c.lease!=INVALID_HANDLE_VALUE) << std::endl;
    }
}
