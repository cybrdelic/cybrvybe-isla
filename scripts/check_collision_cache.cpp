// CPU-only correctness and timing checks. Run scripts/check_collision_cache.py.
#include "physics/bvh_cache.hpp"
#include <chrono>
#include <cstdio>
#include <fstream>
#include <stdexcept>

using namespace aether;
using Clock=std::chrono::steady_clock;
static double ms(Clock::time_point start) {
    return std::chrono::duration<double,std::milli>(Clock::now()-start).count();
}
static void check(bool condition) {
    if(!condition)throw std::runtime_error("collision cache reference mismatch");
}
static void transforms(){
    Registry reg;
    TransformSnapshot cache;
    auto add=[&](u32 n){
        for (u32 i=0; i<n; ++i) {
            Entity e=reg.create();
            Transform t;
            t.position=glm::vec3(float(i)*.5f, -1.f, float(i%11));
            t.scale=glm::vec3(i%5?1.f:-1.f,1.1f,.5f);
            t.rotation=glm::angleAxis(float(i)*.007f, glm::vec3(0,1,0));
            reg.emplace<Transform>(e,t);
            reg.emplace<PrevTransform>(e,PrevTransform{});
        }
    };
    auto verify=[&]{
        cache.update(reg);
        reg.each<Transform>([&](Entity e,const Transform& tf){
            if(!reg.has<PrevTransform>(e))return;
            auto ref=tf.matrix();
            check(!std::memcmp(&ref,&reg.get<PrevTransform>(e).matrix,sizeof(ref)));
        });
    };
    add(19);
    verify();
    add(25729);
    verify();
    auto baseline=[&]{
        auto* previous=reg.components<PrevTransform>();
        reg.each<Transform>([&](Entity e,const Transform& tf){
            if(previous->has(e))previous->get(e).matrix=tf.matrix();
        });
    };
    auto measure=[&](bool reuse){
        auto start=Clock::now();
        for(int i=0;i<80;++i){
            for(Entity e=25733;e<25748;++e)reg.get<Transform>(e).position.x+=.025f;
            if(reuse)cache.update(reg); else baseline();
        }
        return ms(start)/80;
    };
    for(int i=0;i<3;++i){
        verify();
        double ref=measure(false);
        double cached=measure(true);
        std::printf("25,748 transforms, 15 moving, 80 samples: direct %.4f ms, reuse %.4f ms\n",ref,cached);
        verify();
    }
    reg.get<PrevTransform>(123).matrix=glm::mat4(0);
    reg.get<Transform>(124).position.y=-0.f;
    reg.get<Transform>(88).position=glm::vec3(-5.f,100.f,200.f);
    verify();
    verify();
    reg.remove<PrevTransform>(750);
    verify();
    reg.emplace<PrevTransform>(750,PrevTransform{});
    verify();
    reg.destroy(346);
    verify();
    reg.clear();
    add(25748);
    verify();
}

static void mapped(int argc, char** argv){
    const char* fixture="fixture.bvh";
    BvhCacheHeader h{};
    std::memcpy(h.magic,"AETHBVH1",8);
    h.keyHash=124;
    h.nTris=1;
    h.nodeCount=1;
    TriBVHNode node{};
    node.triCount=1;
    const u32 index=0;
    {
        std::ofstream out(fixture,std::ios::binary);
        out.write(reinterpret_cast<const char*>(&h),sizeof h);
    }
    check(!mapCollisionTree(fixture,124,1));
    {
        std::ofstream out(fixture,std::ios::binary|std::ios::app);
        out.write(reinterpret_cast<const char*>(&node),sizeof node);
        out.write(reinterpret_cast<const char*>(&index),sizeof index);
    }
    check(!mapCollisionTree(fixture,125,1));
    check(!mapCollisionTree(fixture,124,2));
    auto valid=mapCollisionTree(fixture,124,1);
    check(valid && valid->view().nodes[0].triCount==1 && valid->view().triIndices[0]==0);
    if(argc<2){
        std::puts("No local garden wall cache. Checked fixture only.");
        return;
    }
    for(int i=0;i<3;++i){
        auto t0=Clock::now();
        std::ifstream input(argv[1],std::ios::binary);
        input.read(reinterpret_cast<char*>(&h),sizeof h);
        check(input.good() && h.nTris==2360004);
        StaticMeshBVH direct;
        direct.nodes.resize(h.nodeCount);
        direct.triIndices.resize(h.nTris);
        const auto nb=h.nodeCount*sizeof(TriBVHNode), ib=h.nTris*sizeof(u32);
        input.read(reinterpret_cast<char*>(direct.nodes.data()),nb);
        input.read(reinterpret_cast<char*>(direct.triIndices.data()),ib);
        check(input.good());
        double before=ms(t0);
        t0=Clock::now();
        auto mappedTree=mapCollisionTree(argv[1],h.keyHash,h.nTris);
        check(mappedTree && mappedTree->view().nodes.size()==h.nodeCount && mappedTree->view().triIndices.size()==h.nTris);
        double after=ms(t0);
        t0=Clock::now();
        check(!std::memcmp(direct.nodes.data(),mappedTree->view().nodes.data(),nb));
        check(!std::memcmp(direct.triIndices.data(),mappedTree->view().triIndices.data(),ib));
        std::printf("Garden wall, %u nodes. Heap %.3f ms. Map %.3f ms. Full byte comparison %.3f ms.\n",h.nodeCount,before,after,ms(t0));
    }
}
int main(int argc,char** argv) {
    transforms();
    mapped(argc,argv);
    std::puts("PASS transform history and static collision data");
}
