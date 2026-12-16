#pragma once
#include "scene/scene.hpp"
#include "core/log.hpp"
#include <algorithm>
#include <cmath>
#include <cstring>
#include <cstdlib>
#include <execution>
#include <map>
#include <string_view>

namespace aether::isla_vista {
// Local wind is evaluated once per plant group, independent of camera position.
// The transforms apply only to tracing instances, never collision or authored data.
struct Breeze {
    enum Kind { Palm, Grass, Hedge } kind;
    glm::vec3 pivot{}, lever{};
    float frequency{}, compliance{};
    glm::vec3 bend{}, velocity{};
    float deferredWind=0.f;
    glm::mat4 current{1.f}, previous{1.f};
};

struct Contact {
    glm::vec3 point{},velocity{};
    float radius=0;
};
inline Contact brush;
inline float windSpeed = 3.6f;
inline bool weatherEnabled() {
    static const bool on=[] {
        const char* test=std::getenv("IV_WEATHER_TEST");
        return !test || std::string_view(test)!="before";
    }();
    return on;
}
inline bool coastalStudy(const Scene& s) {
    return std::string_view(s.environment().envMapPath).ends_with("isla-air-v1.hdr");
}

// Shared advecting coastal gust field sampled identically by palms, grass, hedges, avatar hair & clothing.
inline glm::vec3 sampleWindVelocity(const glm::vec3& worldPos, float t, float speed = windSpeed) {
    if (!weatherEnabled() || speed <= 1e-4f) return glm::vec3(0.f);
    const glm::vec3 dir(.8f, 0.f, -.6f), side(.6f, 0.f, .8f);
    const float x = glm::dot(worldPos, dir) - speed * t;
    const float z = glm::dot(worldPos, side);
    const float gust = 1.f + .29f * std::sin(.53f * x + .31f * z)
                           + .19f * std::sin(1.18f * x - .41f * z)
                           + .09f * std::sin(2.70f * x + 1.33f * z);
    return speed * gust * (dir + .18f * std::sin(.88f * x + .24f * z) * side);
}

inline void advance(Breeze& b,float t,float dt,float speed,float ampScale=1.f) {
    b.previous=b.current;
    // Frozen spatial gusts advect downwind. Small patches see faster fluctuations.
    const auto center=b.pivot+.55f*b.lever;
    const auto wind=sampleWindVelocity(center, t, speed) * ampScale;
    // Reduced torsional mode. Quadratic cross-flow drag, length-dependent
    // compliance and a critically damped response, integrated exactly per step.
    auto target=b.compliance*glm::length(wind)*wind;
    if(brush.radius>0 && b.kind!=Breeze::Palm && std::abs(center.y-brush.point.y)<1.65f){
        glm::vec3 away=center-brush.point;
        away.y=0;
        float d=glm::length(away);
        float amount=1-glm::smoothstep(.08f,brush.radius,d);
        target+=amount*(away*(.45f/std::max(.04f,d))+.032f*brush.velocity);
    }
    if(b.kind==Breeze::Palm) target=glm::cross(glm::normalize(b.lever),target);
    const float limit=b.kind==Breeze::Grass?.36f:(b.kind==Breeze::Palm?.105f:.065f);
    target*=limit/std::max(limit,glm::length(target));
    const float w=b.frequency;
    const float decay=std::exp(-w*dt);
    const auto dx=b.bend-target;
    const auto kick=b.velocity+w*dx;
    b.bend=target+(dx+dt*kick)*decay;
    b.velocity=(b.velocity-w*dt*kick)*decay;
    if(speed==0.f && glm::length(b.bend)<1.e-6f) { b.bend={}; b.velocity={}; }
    glm::mat4 m(1.f);
    if(b.kind==Breeze::Palm){
        float a=glm::length(b.bend);
        if(a>1.e-7f) m=glm::mat4_cast(glm::angleAxis(a,b.bend/a));
    } else {
        // First-order shear about the planting plane, coherent across materials.
        m[1]+=glm::vec4(b.bend,0.f);
    }
    m[3]=glm::vec4(b.pivot-glm::mat3(m)*b.pivot,1.f);
    b.current=m;
}

// Preserve each five-point cross section of the exported lamina. Integrate
// successive tangent rotations down the centreline, without stretching it.
struct Leaflets {
    std::vector<VertexGPU> rest;
    std::vector<glm::vec2> modes; // angle and angular velocity, one per blade
    glm::mat4 world{1.f};
    bool bent=false;
};

inline bool flexPinnae(MeshData& mesh, Leaflets& state, const Breeze& b,
                       const glm::vec3& eye, float t, float dt, float speed,
                       const glm::vec3* camFwd = nullptr) {
    auto& deform=mesh.deform;
    const bool gpu=deform.ready && deform.kind==1;
    const bool cpu=!gpu || deform.validate;
    constexpr size_t stride=17*5;
    const auto blades=mesh.vertices.size()/stride;
    auto reset=[&]{
        if(cpu) mesh.vertices.swap(state.rest);
        state.rest.clear();
        state.modes.clear();
        state.bent=false;
        if(gpu) {
            deform.frame.assign(blades*sizeof(glm::vec4),0);
            deform.pending=true;
        }
        mesh.gpuDirty=true;
    };
    const glm::vec3 toCenter = (b.pivot + .55f * b.lever) - eye;
    const float distance = glm::length(toCenter);
    const bool behindCam = camFwd && (distance > 2.2f) && (glm::dot(toCenter, *camFwd) < -0.25f * distance);
    const float lod = behindCam ? 0.f : (1.f - glm::smoothstep(4.f, 8.f, distance));
    if(lod==0.f && !state.bent)return false;
    if(lod==0.f) {
        reset();
        return true;
    }
    if(!state.bent){
        if(speed==0.f)return false;
        if(cpu) state.rest=mesh.vertices;
        state.modes.assign(mesh.vertices.size()/stride,glm::vec2(0.f));
        state.bent=true;
    }
    // One axis and amplitude per blade. Both paths share the same damped
    // mode integration and the GPU keeps the immutable rest geometry.
    if(gpu){
        deform.frame.resize(blades*sizeof(glm::vec4));
        std::memset(deform.frame.data(),0,deform.frame.size());
        deform.pending=true;
    }
    const glm::vec3 wind(.8f,0.f,-.6f);
    const auto localWind=glm::normalize(glm::inverse(glm::mat3(state.world))*wind);
    bool settled=true;
    for(size_t k=0;k<state.modes.size();++k){
        const auto* src=(cpu?state.rest:mesh.vertices).data()+stride*k;
        auto* dst=mesh.vertices.data()+stride*k;
        const auto arm=src[82].position-src[2].position;
        float span=glm::length(arm);
        if(span<.001f)continue;
        glm::vec3 axis=glm::cross(arm/span,localWind);
        const float drag=glm::length(axis);
        if(drag<.001f)continue;
        axis/=drag;
        auto root=glm::vec3(state.world*glm::vec4(src[2].position,1.f));
        float along=glm::dot(root,wind)-speed*t;
        float lateral=.6f*root.x+.8f*root.z;
        float gust=1.f+.29f*std::sin(.53f*along+.31f*lateral)
                       +.19f*std::sin(1.18f*along-.41f*lateral)
                       +.16f*std::sin(3.1f*along+2.7f*lateral+src[2].v);
        const float target=std::min(.27f,.018f*span*span*drag*speed*speed*gust*gust);
        const float w=12.f/std::sqrt(std::max(.08f,span));
        auto& mode=state.modes[k];
        const float d=mode.x-target, j=mode.y+w*d, decay=std::exp(-w*dt);
        mode={target+(d+dt*j)*decay,(mode.y-w*dt*j)*decay};
        settled &= std::abs(mode.x)<1.e-6f;
        if(gpu){
            const glm::vec4 packet(axis,mode.x*lod);
            std::memcpy(deform.frame.data()+k*sizeof(packet),&packet,sizeof(packet));
            if(!cpu) continue;
        }
        glm::vec3 center=src[2].position;
        for(int row=1;row<=16;++row) {
            int i=row*5+2;
            float s=(float(row)-.5f)/16.f;
            float angle=mode.x*lod*s*(2.f-s);
            // Normalized small-angle quaternion keeps the frame orthogonal.
            auto rot=glm::mat3_cast(glm::normalize(glm::quat(1.f,.5f*angle*axis)));
            center+=rot*(src[i].position-src[i-5].position);
            for(int v=i-2;v<=i+2;v++){
                dst[v].position=center+rot*(src[v].position-src[i].position);
                dst[v].normal=rot*src[v].normal;
                dst[v].tangent=glm::vec4(rot*glm::vec3(src[v].tangent),src[v].tangent.w);
            }
        }
    }
    if(speed==0.f && settled) {
        reset();
    }
    mesh.gpuDirty=true;
    return true;
}

inline void stepBreeze(Scene& scene,float t,float dt,const glm::vec3& eye,
                       const glm::vec3* camFwd = nullptr) {
    auto& reg=scene.registry();
    const auto& patches=reg.view<Breeze>();
    if(patches.empty()) return;
    struct Work { MeshData* mesh; Leaflets* state; const Breeze* breeze; bool moved=false; };
    std::vector<Work> blades;
    bool moving=false;
    auto* gusts=reg.components<Breeze>();
    auto* leaves=reg.components<Leaflets>();
    for(auto e:patches){
        auto& b=gusts->get(e);
        float grassAmp = 1.f;
        if(b.kind==Breeze::Grass && camFwd) {
            const glm::vec3 toGrass = b.pivot - eye;
            const float d2 = glm::dot(toGrass, toGrass);
            const float dist = std::sqrt(d2);
            const bool behind = (d2 > 16.f && glm::dot(toGrass, *camFwd) < -0.25f * dist);
            grassAmp = behind ? 0.f : (1.f - glm::smoothstep(16.f, 24.f, dist));
            if(grassAmp <= 0.001f && glm::length(b.bend) < 1.e-4f && glm::length(b.velocity) < 1.e-4f) {
                b.previous = b.current;
                continue;
            }
        }
        // Distant canopies retain their last pose in the TLAS between
        // updates. Consume accumulated time immediately on re-entry.
        const auto offset=b.pivot-eye;
        const float d2=glm::dot(offset,offset);
        if(camFwd && b.kind!=Breeze::Grass && d2>3600.f && dt>0.f && windSpeed>0.f) {
            const float interval=d2>14400.f ? .080f : .040f;
            if(b.deferredWind+dt<interval) {
                b.deferredWind+=dt;
                b.previous=b.current;
                continue;
            }
        }
        advance(b,t,std::clamp(dt+b.deferredWind,0.f,.1f),windSpeed,grassAmp);
        b.deferredWind=0.f;
        moving |= b.current!=b.previous;
        if(b.kind==Breeze::Palm && leaves && leaves->has(e)) {
            auto& mesh=scene.meshes()[reg.get<MeshRenderer>(e).meshId];
            auto& state=leaves->get(e);
            const glm::vec3 toCenter = (b.pivot + .55f * b.lever) - eye;
            const float dist = glm::length(toCenter);
            const bool behindCam = camFwd && (dist > 2.2f) && (glm::dot(toCenter, *camFwd) < -0.25f * dist);
            if(state.bent || (windSpeed>0 && dist<8.f && !behindCam))
                blades.push_back({&mesh,&state,&b});
        }
    }
    // Each partition owns a unique vertex stream. Keep all ECS lookups
    // on the render thread and join before Vulkan reads the changed streams.
    auto tick=[&](Work& w) {
        w.moved=flexPinnae(*w.mesh,*w.state,*w.breeze,eye,t,std::clamp(dt,0.f,.1f),windSpeed,camFwd);
    };
#ifdef _MSC_VER
    if(blades.size()>4)std::for_each(std::execution::par,blades.begin(),blades.end(),tick);
    else
#endif
    for(auto& w:blades) tick(w);
    for(const auto& w:blades) moving |= w.moved;
    if(moving) scene.bumpVisualVersion();
}

// The growth exporter stores one 55-section, 11-point rib per frond and
// complete 17 x 5 pinnae in identical order. Reject any unexpected topology.
// Only partition existing triangles. Never trim, duplicate or resample a leaf.
inline bool partition(const MeshData& mesh,size_t n,std::vector<MeshData>& pieces) {
    if(!n || mesh.vertices.empty() || mesh.vertices.size()%n || mesh.indices.size()%3) return false;
    const size_t stride=mesh.vertices.size()/n;
    pieces.resize(n);
    for(size_t i=0;i<n;++i) {
        auto& dst=pieces[i];
        dst.name=mesh.name+" / "+std::to_string(i);
        dst.alphaTested=mesh.alphaTested;
        dst.vertices.assign(mesh.vertices.begin()+i*stride,mesh.vertices.begin()+(i+1)*stride);
        computeBounds(dst);
    }
    for(size_t k=0;k<mesh.indices.size();k+=3) {
        const auto j=mesh.indices[k]/stride;
        if(j>=n) return false;
        for(int a=0;a<3;++a){
            auto index=mesh.indices[k+a];
            if(index/stride!=j) return false;
            pieces[j].indices.push_back(static_cast<u32>(index%stride));
        }
    }
    return std::all_of(pieces.begin(),pieces.end(),[](const auto& m){return !m.indices.empty();});
}

inline void bindBreeze(Scene& scene) {
    auto& reg=scene.registry();
    struct Pair { Entity rib=INVALID_ENTITY, leaf=INVALID_ENTITY; };
    std::map<std::string,Pair> crowns;
    std::vector<unsigned> uses(scene.meshes().size(),0);
    size_t grass=0,hedge=0,fronds=0;
    for(auto e:reg.view<MeshRenderer>()){
        const auto& mr=reg.get<MeshRenderer>(e);
        const auto& m=scene.meshes()[mr.meshId];
        const std::string_view mat=scene.materials()[mr.materialId].name;
        const auto& tr=reg.get<Transform>(e);
        ++uses[mr.meshId];
        // The originals use per-leaf simulation. Shared instances sway as
        // one crown around a common pivot for both leaflets and ribs.
        if((mat=="Palm 70 Leaf rib" || mat=="6570 canopy") &&
           m.name.starts_with("6570 / ") && glm::length(tr.position)>1.f){
            const glm::vec3 base=m.name.starts_with("6570 / West specimen")?glm::vec3(85.94f,3.65f,19.94f):
                m.name.starts_with("6570 / Court left")?glm::vec3(88.96f,3.51f,17.20f):
                m.name.starts_with("6570 / Court right")?glm::vec3(90.f,3.62f,17.f):glm::vec3(82.36f,2.53f,18.78f);
            reg.emplace<Breeze>(e,Breeze{Breeze::Palm,glm::vec3(tr.matrix()*glm::vec4(base,1)),{0,1,0},6.f,.00061f});
            continue;
        }
        if(mat.starts_with("Tiller ")){
            reg.emplace<Breeze>(e,Breeze{Breeze::Grass,tr.position,{},18.f,.009f});
            ++grass;
        } else if(m.name.starts_with("6570 / Coprosma")){
            reg.emplace<Breeze>(e,Breeze{Breeze::Hedge,{90.f,-.27f,16.f},{},8.f,.00145f});
            ++hedge;
        } else if(mat=="Palm 70 Leaf rib" && m.name.ends_with(" sheath margins"))
            crowns[m.name.substr(0,m.name.size()-15)].rib=e;
        else if(mat=="6570 canopy" && m.name.ends_with(" crown"))
            crowns[m.name.substr(0,m.name.size()-6)].leaf=e;
    }
    for(auto& [name,pair]:crowns){
        if(pair.rib==INVALID_ENTITY || pair.leaf==INVALID_ENTITY) continue;
        const auto rib=reg.get<MeshRenderer>(pair.rib), leaf=reg.get<MeshRenderer>(pair.leaf);
        auto& meshes=scene.meshes();
        size_t size=meshes[rib.meshId].vertices.size();
        constexpr size_t stride=55*11;
        const size_t n=size/stride;
        std::vector<MeshData> stalks,blades;
        if(!n || size%stride || meshes[leaf.meshId].vertices.size()%(n*85) ||
           !partition(meshes[rib.meshId],n,stalks) || !partition(meshes[leaf.meshId],n,blades)) continue;
        const auto tf=reg.get<Transform>(pair.rib);
        const auto world=tf.matrix();
        if(world!=reg.get<Transform>(pair.leaf).matrix()) continue;
        for(size_t i=0;i<n;++i){
            const auto& v=stalks[i].vertices;
            const glm::vec3 pivot=glm::vec3(world*glm::vec4(v[3].position,1.f));
            const auto arm=glm::mat3(world)*(v[stride-8].position-v[3].position);
            const float span=std::max(.1f,glm::length(arm));
            const Breeze b{Breeze::Palm,pivot,glm::length(arm)>.01f?arm:glm::vec3(0,1,0),
                           10.f/std::sqrt(span),.00032f*span*span};
            auto attach=[&](Entity e,MeshRenderer mr,MeshData& data,bool isBlade){
                if(isBlade){data.dynamic=true;data.deform.kind=1;}
                if(i==0 && uses[mr.meshId]>1){
                    // Preserve the shared source, or copies lose all but one frond.
                    const auto id=scene.addMesh(std::move(data));
                    reg.get<MeshRenderer>(e).meshId=id;
                }
                else if(i==0) scene.meshes()[mr.meshId]=std::move(data);
                else {
                    e=reg.create();
                    mr.meshId=scene.addMesh(std::move(data));
                    reg.emplace<Transform>(e,tf);
                    reg.emplace<PrevTransform>(e,PrevTransform{world});
                    reg.emplace<MeshRenderer>(e,mr);
                }
                reg.emplace<Breeze>(e,b);
                if(isBlade)reg.emplace<Leaflets>(e,Leaflets{{},{},world});
            };
            bool separated=true;
            for(size_t j=0;j<blades[i].indices.size();j+=3) {
                auto& index=blades[i].indices;
                separated &= index[j]/85==index[j+1]/85 && index[j]/85==index[j+2]/85;
            }
            attach(pair.rib,rib,stalks[i],false);
            attach(pair.leaf,leaf,blades[i],separated);
            ++fronds;
        }
    }
    AETHER_INFO("Coast","Wind bound to %zu palm fronds, %zu grass instances, %zu hedge meshes",fronds,grass,hedge);
}
} // namespace aether::isla_vista
