"""CPU-only instance collection regression. Run from cybrvybe-isla on Windows."""
from pathlib import Path
from subprocess import run, STDOUT
root = Path(__file__).resolve().parents[1]
folder = root/'out'/'instance-check'
folder.mkdir(exist_ok=True, parents=True)
ninja=(root/'build-fast/build.ninja').read_text()
target=ninja.split('vk_accel.cpp.obj: CXX_COMPILER',1)[1].split('\n\n')[0]
includes=next(l.split(' = ')[1] for l in target.splitlines() if l.startswith('  INCLUDES'))
defines=next(l.split(' = ')[1] for l in target.splitlines() if l.startswith('  DEFINES'))
# Compile only the collection routine. No Vulkan imports, mapped writes or window.
src=(root/'src/gpu/vk_accel.cpp').read_text()
body=src[src.index("void VkAccelManager::collectInstances"):src.index("void VkAccelManager::updateDynamicMeshesAndBuildTLAS")]
hdr=(root/'src/gpu/vk_accel.hpp').read_text().replace('private:', 'public:').replace('#pragma once','')
code = r'''
namespace aether::street_perf { inline constexpr bool baseline=false; }
namespace aether {inline bool referenceFrameWork=false;}
#include "scene/isla_vista/breeze.hpp"
#include <array>
#include <cstring>
#include <stdexcept>
''' + hdr + '\nnamespace aether {\n'+body+'\n}\n'+r'''
using namespace aether;
static void require(bool b){if(!b) throw std::runtime_error("staging mismatch");}
int main(){
    Scene scene;
    VkAccelManager acc;
    auto& reg=scene.registry();
    scene.materials().resize(8);
    scene.materials()[3].gpu.transmission=.8f;
    acc.m_meshes.resize(512);
    for(u32 i=0;i<512;++i){
        auto& m=acc.m_meshes[i];
        m.dynamic=(i%53==0);
        m.vertexBuffer.address=100+i;
        m.prevVertexBuffer.address=200+i;
        m.indexBuffer.address=300+i;
        m.blasAddress=400+i;
        m.currVbIdx=i%2;
        m.hasPrevVb=m.refitThisFrame=m.dynamic;
    }
    acc.m_syncedTopologyVersion=scene.topologyVersion();
    acc.m_syncedClearVersion=scene.clearVersion();
    for(unsigned i : {2u,5u,122u,232u}){
        for(unsigned j=0;j<5;++j){
            auto& child=acc.m_meshes[i].parts.emplace_back();
            child.blasAddress=5000+i*10+j;
            child.vertexBuffer.address=10000+i*10+j;
            child.indexBuffer.address=20000+i*10+j;
        }
    }
    VkAccelManager::InstanceBatch serial;
    auto& parallel=acc.interactiveBatch();
    require(&acc.interactiveMetadata()==&parallel.metadata);
    std::vector<InstanceGPU> resident;
    std::vector<VkAccelerationStructureInstanceKHR> tlas;
    size_t transferred=0;
    auto compare=[&]{
        scene.environment().envMapPath="serial.hdr";
        acc.collectInstances(scene,serial);
        scene.environment().envMapPath="isla-air-v1.hdr";
        acc.collectInstances(scene,parallel);
        require(serial.valid && parallel.valid && serial.dynamic==parallel.dynamic && serial.motion==parallel.motion);
        require(serial.dynamicSlots==parallel.dynamicSlots && serial.vk.size()==parallel.vk.size());
        require(serial.metadata.size()==parallel.metadata.size());
        const bool resized=resident.size()!=parallel.metadata.size();
        resident.resize(parallel.metadata.size());
        tlas.resize(parallel.vk.size());
        transferred=parallel.upload(resident.data(),parallel.metadata,resized);
        parallel.upload(tlas.data(),parallel.vk,resized);
        if(!resident.empty()){
            require(!std::memcmp(resident.data(),serial.metadata.data(),resident.size()*sizeof(InstanceGPU)));
            require(!std::memcmp(tlas.data(),serial.vk.data(),tlas.size()*sizeof(tlas[0])));
        }
        size_t slot=0;
        for(Entity e:reg.view<MeshRenderer>()){
            const auto& m=reg.get<MeshRenderer>(e);
            if(!m.visible || m.meshId>=512)continue;
            bool glass=scene.materials()[m.materialId].gpu.transmission>.7f;
            unsigned mask=(m.primaryVisible?8:0)|(m.castShadows&&!glass?2:0)|(m.secondaryVisible?(glass?1:245):0);
            if(!mask)continue;
            require(slot<parallel.metadata.size());
            const auto& vk=parallel.vk[slot];
            const auto& meta=parallel.metadata[slot];
            require(meta.entityId==e+1 && vk.instanceCustomIndex==slot && vk.mask==mask);
            require(vk.accelerationStructureReference==400+m.meshId && meta.indexAddress==300+m.meshId);
            require(!std::memcmp(&vk,&serial.vk[slot],sizeof(vk)));
            require(!std::memcmp(&meta,&serial.metadata[slot],sizeof(meta)));
            ++slot;
            for(auto& part:acc.m_meshes[m.meshId].parts){
                const auto& v=parallel.vk.at(slot);
                const auto& c=parallel.metadata.at(slot);
                require(v.instanceCustomIndex==slot && v.mask==mask && v.accelerationStructureReference==part.blasAddress);
                require(c.entityId==meta.entityId && c.materialId==meta.materialId && c.flags==meta.flags);
                require(c.vertexAddress==part.vertexBuffer.address && c.indexAddress==part.indexBuffer.address);
                require(c.model==meta.model && c.prevModel==meta.prevModel);
                ++slot;
            }
        }
        require(slot==parallel.metadata.size());
    };
    compare();
    for(unsigned i=0;i<4103;++i){
        auto e=reg.create();
        reg.emplace<MeshRenderer>(e,MeshRenderer{i%513,i%8,i%19!=0,i%13!=0,i%7!=0,i%11!=0});
        Transform t;
        t.position={float(i%790),.2f,float(i%17)};
        t.rotation=glm::angleAxis(float(i%11),glm::vec3(0,1,0));
        if(i%37)reg.emplace<Transform>(e,t);
        if(i%23)reg.emplace<PrevTransform>(e,PrevTransform{t.matrix()});
        if(i%5==0){
            isla_vista::Breeze b{};
            b.current[3][0]=.002f;
            reg.emplace<isla_vista::Breeze>(e,b);
        }
        if(i%41==0)reg.emplace<RigidBody>(e);
        if(i==4094 || i==4095 || i==4096) compare();
    }
    compare();
    reg.remove<MeshRenderer>(5);
    reg.get<MeshRenderer>(7).visible=false;
    reg.get<MeshRenderer>(16).castShadows=false;
    reg.get<Transform>(17).position.z-=.1f;
    scene.bumpTransformVersion();
    compare();
    // A visual-only edit may change just one frond. Keep the rigid records,
    // and compare both new and old transforms to an independent serial build.
    compare();
    require(!parallel.staticInputs.empty() && !parallel.allStaticUnchanged);
    auto keyFor=[&](Entity e) -> u32 {
        for(size_t i=0;i<parallel.metadata.size();++i)
            if(parallel.metadata[i].entityId==e+1) return parallel.staticInputs[i].meshId;
        throw std::runtime_error("missing instance");
    };
    require(keyFor(1)==1 && keyFor(10)==INVALID_ENTITY && keyFor(53)==INVALID_ENTITY);
    auto& b=reg.get<isla_vista::Breeze>(10);
    b.previous=b.current;
    b.current[3][1]+=.1f;
    scene.bumpVisualVersion();
    compare();
    require(keyFor(10)==INVALID_ENTITY);
    auto& tr=reg.get<Transform>(1);
    auto& prev=reg.get<PrevTransform>(1);
    tr.position.x+=1.f;
    tr.rotation=glm::angleAxis(.125f,glm::vec3(1,0,0));
    tr.scale={2.f,.5f,1.f};
    compare();
    require(keyFor(1)==INVALID_ENTITY);
    prev.matrix=tr.matrix();
    compare();
    require(keyFor(1)==1);
    prev.matrix[3].z+=1.f;
    compare();
    require(keyFor(1)==INVALID_ENTITY);
    reg.remove<PrevTransform>(1);
    compare();
    require(keyFor(1)==1);
    reg.emplace<AnimatedNode>(1);
    reg.emplace<ClothBody>(2);
    reg.emplace<SkinnedMesh>(3);
    reg.emplace<RigidBody>(4);
    compare();
    for(Entity e=1;e<=4;++e) require(keyFor(e)==INVALID_ENTITY);
    reg.remove<AnimatedNode>(1);
    reg.remove<ClothBody>(2);
    reg.remove<SkinnedMesh>(3);
    reg.remove<RigidBody>(4);
    auto& mesh=reg.get<MeshRenderer>(1);
    mesh.materialId=3;
    mesh.primaryVisible=false;
    mesh.castShadows=false;
    compare();
    scene.materials()[3].gpu.transmission=.7f;
    compare();
    mesh.meshId=53;
    compare();
    require(keyFor(1)==INVALID_ENTITY);
    mesh.meshId=2;
    compare();
    require(keyFor(1)==2);
    mesh.visible=false;
    compare();
    mesh.visible=true;
    compare();
    parallel.valid=false;
    compare();
    scene.bumpTopologyVersion();
    acc.collectInstances(scene,parallel);
    require(!parallel.valid);
    acc.m_syncedTopologyVersion=scene.topologyVersion();
    compare();
    // A completely steady, visible set must hit every retained slot.
    for(auto e:reg.view<MeshRenderer>()){
        reg.get<MeshRenderer>(e)=MeshRenderer{1,1};
        if(!reg.has<Transform>(e))reg.emplace<Transform>(e);
        reg.remove<PrevTransform>(e);
        reg.remove<isla_vista::Breeze>(e);
        reg.remove<RigidBody>(e);
    }
    compare();
    compare();
    require(parallel.allStaticUnchanged);
    referenceFrameWork=true;
    compare();
    require(parallel.staticInputs.empty() && !parallel.allStaticUnchanged);
    referenceFrameWork=false;
    compare();
    compare();
    require(parallel.allStaticUnchanged);
    reg.get<Transform>(7).position.y+=.01f;
    compare();
    require(!parallel.allStaticUnchanged);
    require(transferred>0 && transferred<=32*sizeof(InstanceGPU));
    compare();
    require(parallel.allStaticUnchanged && transferred==0);
    require(parallel.upload(resident.data(),parallel.metadata,true)==resident.size()*sizeof(InstanceGPU));
    for(auto e:reg.view<MeshRenderer>())reg.get<MeshRenderer>(e).visible=false;
    compare();
    scene.bumpTopologyVersion();
    acc.collectInstances(scene,parallel);
    require(!parallel.valid);
}
'''
(folder/'check.cpp').write_text(code)
dev=r'call C:\VSBuildTools\Common7\Tools\VsDevCmd.bat -arch=x64 -host_arch=x64 >nul && '
with (folder/'compile.log').open('w') as f:
    run(dev+'cl /nologo /EHsc /O2 /std:c++20 /DNDEBUG /MD '+defines+' '+includes+' check.cpp',cwd=folder,shell=True,stdout=f,stderr=STDOUT,check=True)
with (folder/'correctness.log').open('w') as f:
    run([str(folder/'check.exe')],cwd=folder,stdout=f,stderr=STDOUT,check=True)
print('PASS byte-exact static reuse, motion, deformation, visibility, masks, sparse removals, topology')
