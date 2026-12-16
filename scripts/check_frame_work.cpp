#include "renderer/frame_work.hpp"
#include <cassert>
#include <cstdio>
#include <random>

using namespace aether;
struct Entry { MaterialGPU gpu; };

int main() {
    MaterialUpload cache;
    std::vector<Entry> entries(326);
    std::vector<MaterialGPU> output(512);
    std::mt19937 rng(6570);
    for (int k=0; k<512; ++k) {
        if (k%19==0) entries.resize(1 + rng()%511);
        if (k%5) {
            auto& g = entries[rng()%entries.size()].gpu;
            g.baseColor.x = (rng()%1000)/1000.f;
            g.albedoTex = int(rng()%200)-4;
            g.normalTex = int(rng()%200)-4;
            g.mrTex = int(rng()%200)-4;
            g.emissiveTex = int(rng()%200)-4;
        }
        int limit = (k/23)%2 ? 136 : 124;
        const auto range = cache.write(entries,limit,output.data(),false);
        if (k==0 || k%23==0) assert(range.first==0 && range.end==entries.size());
        for (size_t i=0; i<entries.size(); ++i) {
            MaterialGPU ref = entries[i].gpu;
            for (int* index : {&ref.albedoTex,&ref.normalTex,&ref.mrTex,&ref.emissiveTex})
                if (unsigned(*index)>=unsigned(limit)) *index=-1;
            assert(!std::memcmp(&ref, &output[i], sizeof(ref)));
        }
        auto idle=cache.write(entries,limit,output.data(),false);
        assert(idle.first>=idle.end);
    }
    entries.resize(5);
    cache.write(entries,0,output.data(),false);
    entries[3].gpu.metallic = .625f;
    auto one=cache.write(entries,0,output.data(),false);
    assert(one.first==3 && one.end==4);
    cache.source.clear();
    auto replaced=cache.write(entries,0,output.data(),false);
    assert(replaced.first==0 && replaced.end==5);

    for (unsigned flags=0; flags<64; ++flags) {
        const bool entries=flags&1, visible=entries && (flags&2);
        const bool dof=flags&4, pyro=flags&8, fog=flags&16, dlss=flags&32;
        ParticleWork ref, work;
        ref.plan(entries,visible,dof,pyro,fog,dlss,true);
        work.plan(entries,visible,dof,pyro,fog,dlss,false);
        assert(ref.simulate==entries);
        assert(ref.prepare==(entries || dof || (pyro && !dlss)));
        assert(work.simulate==visible);
        const bool bypass=dlss && !dof && !pyro && !fog && !visible;
        assert(work.prepare==(ref.prepare && !bypass));
    }
    for (float step : {.001f,.016f,.05f,.1f}) {
        ParticleWork p;
        p.plan(true,true,false,false,false,true,false);
        p.dispatched(step);
        p.plan(false,false,false,false,false,true,false);
        assert(!p.simulate);
        float age=0.f;
        while (age < 3.f) {
            p.plan(true,false,false,false,false,true,false);
            assert(p.simulate && p.prepare);
            p.dispatched(step);
            age+=std::clamp(step,.004f,.05f);
        }
        for(int i=0;i<40;++i) p.dispatched(step);
        p.plan(true,false,false,false,false,true,false);
        assert(!p.simulate && !p.prepare);
    }
    std::puts("PASS 512 material revisions, exact bytes, idle skips, 64 effect configurations, four particle tail steps");
}
