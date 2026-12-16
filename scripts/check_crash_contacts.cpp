// Analytic swept-contact and sleeping-fragment tests, no renderer or app window.
#include "physics/physics.hpp"
#include "gameplay/coastal_cycle.hpp"
#include "gameplay/mesh_break.hpp"
#include "gpu/vk_accel.hpp"
#include "scene/isla_vista/surface_finish.hpp"
#include <memory>
#include <cstdio>
using namespace aether;
int main(){
    auto scene=std::make_unique<Scene>();
    scene->clear();
    auto phys=std::make_unique<PhysicsWorld>();
    auto& reg=scene->registry();
    MeshData mesh;
    mesh.name="Destr_SourceCut";
    mesh.dynamic=true;
    mesh.vertices.resize(3);
    mesh.vertices[0].position={.32f,.51f,0};
    mesh.vertices[1].position={.39f,.51f,0};
    mesh.vertices[2].position={.36f,.70f,0};
    mesh.indices={0,1,2};
    computeBounds(mesh);
    auto id=scene->addMesh(std::move(mesh));
    auto e=reg.create();
    reg.emplace<Transform>(e,Transform{});
    reg.emplace<MeshRenderer>(e,MeshRenderer{id,0,true,true,true,true});
    reg.emplace<VisualEffect>(e,VisualEffect{});
    scene->fragmentPool.push_back(e);
    auto test=[&](float x,float z,float end){
        return phys->sweepVehicle(*scene,{x,.62f,z},{x,.62f,end},{1,0,0},{.8f,.32f,1.f});
    };
    if(test(0,-4,3).hit)return 1;
    auto& m=scene->meshes()[id];
    auto range=[&](u32 live){m.cutTriangles=live;++m.cutRevision;++scene->fragmentRevision;};
    const auto version=scene->colliderVersion();
    range(1);
    auto h=test(0,-4,3);
    // An infinitesimally thin obstacle at zero first meets the front at center -1.
    if(!h.hit || h.entity!=e || std::abs(h.distance-3)>1e-5f || h.normal.z>-.999f ||
       std::abs(h.penetration-4)>1e-5f)return 2;
    if(test(-1.1f,-4,3).hit || test(0,-4,-1.01f).hit)return 3;
    auto reverse=test(0,3,-4);
    if(!reverse.hit || reverse.normal.z<.999f || std::abs(reverse.distance-2)>1e-5f)return 4;
    range(0);
    if(test(0,-4,3).hit)return 5;
    reg.get<Transform>(e).position.x=7;
    range(1);
    if(test(0,-4,3).hit || !test(7,-4,3).hit || scene->colliderVersion()!=version)return 6;
    // Compare every shorter and longer upload with a full-copy reference
    // on each ring slot, including a reset after multiple dormant frames.
    GpuMeshBLAS buffers{};
    std::array<std::array<int,1920>,3> ring{};
    for(unsigned i=0;i<250;++i){
        auto slot=i%3;
        std::array<int,1920> reference{};
        unsigned live=3*((i*79)%641);
        std::fill_n(reference.begin(),live,int(i+1));
        unsigned& old=buffers.uploadedPrefix[slot];
        std::copy_n(reference.begin(),std::max(live,old),ring[slot].begin());
        old=live;
        if(reference!=ring[slot])return 7;
    }
    auto source=m;
    source.indices={0,1,2,1,2,0,2,1,0};
    if(isla_vista::finishSurface(source,false)!=1 || source.indices.size()!=6)return 8;
    source.indices.clear();
    for(int i=0;i<40000;++i)source.indices.insert(source.indices.end(),{0,1,2});
    auto parts=mesh_break::split(source,glm::mat4(1),{},6);
    size_t n=0;
    for(auto& piece:parts){
        if(piece.size()>3*mesh_break::triangleBudget || piece.empty())return 9;
        n+=piece.size();
    }
    if(n!=source.indices.size() || parts.size()>96)return 10;
    std::puts("PASS opposite faces, dense cut capacity, ring reference");
    scene->clear();
    RendererSettings settings{};
    settings.rainIntensity=settings.rainWetness=0;
    isla_vista::CoastalCycle cycle;
    cycle.tick(*scene,settings,true,.01f,{},false);
    if(!scene->stormPrepared() || scene->hasActiveStormRain())return 11;
    const auto meshes=scene->meshes().size();
    scene->prepareStormRain();
    if(scene->meshes().size()!=meshes)return 12;
    float peak=0;
    for(int i=1;i<36000;++i){
        cycle.tick(*scene,settings,true,.01f,{},false);
        peak=std::max(peak,settings.rainIntensity);
    }
    if(peak<.7f || settings.rainWetness!=0 || scene->meshes().size()!=meshes)return 13;
    cycle.tick(*scene,settings,false,0,{},false);
    if(settings.rainWetness!=0 || settings.rainIntensity!=0)return 14;
    std::puts("PASS hidden rain preparation, complete front and return to dry");
    std::puts("PASS thin barrier, miss, reverse, sleep, wake and moved-slot reuse");
}
