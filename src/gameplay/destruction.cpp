#include "gameplay/structural.hpp"
#include <future>
#include <unordered_map>
#include <cstring>
#include "core/street_perf.hpp"
#include <deque>
#include <sstream>
#include <atomic>
#include <execution>
#include "gameplay/street_save.hpp"
#include "gameplay/destruction.hpp"
#include "gameplay/weapon_audio.hpp"
#include "gameplay/vehicle_sim.hpp"
#include "scene/scene.hpp"
#include "scene/mesh.hpp"
#include "core/log.hpp"

#include <algorithm>
#include <cmath>
#include <string_view>

namespace aether {
struct StructuralWorld {
    struct Site {
        u32 original{},material{};
        std::string key;
        mesh_break::Soup faces;
        std::vector<structure::Cut> history;
        glm::vec3 center{};
        int slot=-1;
        bool gone=false;
    };
    struct Page {u32 id; Entity owner=INVALID_ENTITY;};
    struct Event {Entity entity; structure::Cut cut; glm::vec3 impulse; bool replay=false;};
    struct Seat {Entity entity;glm::vec3 home,velocity;std::string key;};
    std::vector<Seat> seats;
    struct ImpactVariant {
        glm::vec3 anchor;
        // Preserve every vertex attribute, including UV seams and cut caps.
        std::vector<VertexGPU> vertices;
        std::vector<u32> indices,ends;
        size_t pack(const std::vector<mesh_break::Soup>& pieces){
            std::unordered_map<std::string_view,u32> dictionary;
            for(const auto& piece:pieces){
                for(const auto& v:piece){
                    std::string_view key(reinterpret_cast<const char*>(&v),sizeof(v));
                    auto [it,added]=dictionary.emplace(key,u32(vertices.size()));
                    if(added)vertices.push_back(v);
                    indices.push_back(it->second);
                }
                ends.push_back(u32(indices.size()));
            }
            vertices.shrink_to_fit();indices.shrink_to_fit();ends.shrink_to_fit();
            if(street_perf::enabled){
                size_t i=0,k=0;
                for(const auto& piece:pieces){
                    for(const auto& v:piece)
                        if(std::memcmp(&vertices.at(indices.at(i++)),&v,sizeof(v)))
                            throw std::logic_error("fragment vertex mismatch");
                    if(i!=ends.at(k++))throw std::logic_error("fragment boundary mismatch");
                }
            }
            return vertices.capacity()*sizeof(VertexGPU)+(indices.capacity()+ends.capacity())*sizeof(u32);
        }
    };
    // Geometry only. Velocity, energy and fragment masses use the contact-time pose.
    std::map<u32,std::vector<ImpactVariant>> vehicleCuts;
    // Pressure fallback retains all original faces without generating additional cut caps.
    std::map<u32,std::vector<u32>> faceOrder;
    size_t cutBytes=0;
    void prepareGlazing(u32 id,const MeshData& m,int pass){
        if(m.dynamic || m.indices.size()<3 ||
           !(m.name.starts_with("Glass_") || m.name.starts_with("Lights_") ||
             m.name.find("MovingPane_")!=std::string::npos)) return;
        constexpr size_t limit=48ull*1024*1024;
        const auto span=m.aabbMax-m.aabbMin;
        int axis=span.x>span.z?0:2;
        if(!pass && m.indices.size()>=6 && m.indices.size()<=3ull*96*mesh_break::triangleBudget &&
           cutBytes+m.indices.size()/3*sizeof(u32)<=limit && !faceOrder.contains(id)){
            const auto soup=mesh_break::worldSoup(m,glm::mat4(1),96*mesh_break::triangleBudget);
            if(!soup.empty()){
                const int longest=span.y>span[axis]?1:axis;
                std::vector<std::pair<float,u32>> keys;
                keys.reserve(soup.size()/3);
                for(u32 i=0;i<soup.size();i+=3)
                    keys.emplace_back(soup[i].position[longest]+soup[i+1].position[longest]+soup[i+2].position[longest],i);
                std::sort(keys.begin(),keys.end());
                auto& order=faceOrder[id];
                order.reserve(keys.size());
                for(auto key:keys)order.push_back(key.second);
                cutBytes+=order.capacity()*sizeof(u32);
            }
        }
        auto& variants=vehicleCuts[id];
        if(variants.size()!=size_t(pass) || (pass && (span[axis]<.28f || m.indices.size()>3*16384)))return;
        const float fraction=pass==0?.5f:pass==1?.2f:.8f;
        {
            if(cutBytes>=limit)return;
            glm::vec3 anchor=.5f*(m.aabbMax+m.aabbMin);
            anchor[axis]=m.aabbMin[axis]+span[axis]*fraction;
            auto split=mesh_break::split(m,glm::mat4(1),anchor,6);
            if(split.empty())return;
            ImpactVariant packed{};
            packed.anchor=anchor;
            const size_t bytes=packed.pack(split);
            if(cutBytes+bytes>limit)return;
            variants.push_back(std::move(packed));
            cutBytes+=bytes;
        }
    }
    std::vector<mesh_break::Soup> contactGeometry(u32 id,const MeshData& source,const glm::mat4& model,glm::vec3 at,size_t slots)const{
        auto it=vehicleCuts.find(id);
        if(it==vehicleCuts.end())return {};
        const auto linear=glm::mat3(model);
        if(std::abs(glm::determinant(linear))<1.e-12f)return {};
        auto distance=[&](const auto& shape){
            const auto d=glm::vec3(model*glm::vec4(shape.anchor,1))-at;
            return glm::dot(d,d);
        };
        const ImpactVariant* closest=nullptr;
        for(const auto& candidate:it->second)if(candidate.ends.size()<=slots &&
            (!closest || distance(candidate)<distance(*closest)))closest=&candidate;
        if(!closest){
            const auto found=faceOrder.find(id);
            if(found==faceOrder.end())return {};
            const auto& order=found->second;
            constexpr size_t budget=mesh_break::triangleBudget;
            const auto count=std::max<size_t>(2,(order.size()+budget-1)/budget);
            if(count>slots || order.size()*3!=source.indices.size())return {};
            auto soup=mesh_break::worldSoup(source,model,slots*budget);
            if(soup.empty())return {};
            std::vector<mesh_break::Soup> chunks(count);
            for(auto& part:chunks)part.reserve(3*((order.size()+count-1)/count));
            for(size_t i=0;i<order.size();++i){
                auto& part=chunks[i*count/order.size()];
                auto first=soup.begin()+order[i];
                part.insert(part.end(),first,first+3);
            }
            if(street_perf::enabled)
                AETHER_INFO("CompactCut","%s %zu slots, %zu parts, %zu triangles",source.name.c_str(),slots,count,order.size());
            return chunks;
        }
        auto vertices=closest->vertices;
        const auto normals=glm::transpose(glm::inverse(linear));
        for(auto& v:vertices){
            v.position=glm::vec3(model*glm::vec4(v.position,1));
            auto n=normals*v.normal;
            auto t=linear*glm::vec3(v.tangent);
            if(glm::dot(n,n)>1e-12f)v.normal=glm::normalize(n);
            if(glm::dot(t,t)>1e-12f)v.tangent=glm::vec4(glm::normalize(t),v.tangent.w);
        }
        std::vector<mesh_break::Soup> result;
        result.reserve(closest->ends.size());
        u32 start=0;
        for(const auto end:closest->ends){
            auto& piece=result.emplace_back();
            piece.reserve(end-start);
            while(start<end)piece.push_back(vertices[closest->indices[start++]]);
        }
        return result;
    }
    std::map<Entity,Site> sites;
    std::vector<Page> pages;
    std::deque<Event> queue;
    std::future<structure::Result> job;
    float streamCountdown=0;
    struct Bearing {Entity above;glm::vec3 sample;};
    std::map<Entity,std::vector<Bearing>> links;
    std::deque<std::pair<Entity,glm::vec3>> lost;
    void graph(Scene& scene){
        links.clear();
        struct Member { Entity id;glm::vec3 a,b; };
        std::vector<Member> members;
        auto& r=scene.registry();
        for(auto e:r.view<MeshRenderer>()){
            auto& mr=r.get<MeshRenderer>(e);
            if(!mr.visible || mr.meshId>=scene.meshes().size()) continue;
            auto& m=scene.meshes()[mr.meshId];
            if(m.name.find("_member")==std::string::npos || !m.name.starts_with("IV2_")) continue;
            // These generated members use world-space vertices and identity transforms.
            members.push_back({e,m.aabbMin,m.aabbMax});
        }
        std::sort(members.begin(),members.end(),[](auto& a,auto& b){return a.a.x<b.a.x;});
        for(auto& a:members) for(auto& b:members){
            if(b.a.x>a.b.x) break;
            if(a.id==b.id || std::abs(a.b.y-b.a.y)>.05f || b.b.y<=a.b.y+.005f) continue;
            auto lo=glm::max(a.a,b.a),hi=glm::min(a.b,b.b);
            if(hi.x-lo.x<.004f || hi.z-lo.z<.004f) continue;
            links[a.id].push_back({b.id,{(lo.x+hi.x)*.5f,a.b.y,(lo.z+hi.z)*.5f}});
        }
    }
    void sever(Entity e){
        auto it=links.find(e);
        if(it==links.end()) return;
        for(auto& link:it->second) if(lost.size()<512) lost.emplace_back(e,link.sample);
        links.erase(it);
    }
    void lostSupport(Entity e,const mesh_break::Soup& f){
        for(size_t i=0;i+2<f.size() && lost.size()<192;i+=3){
            auto a=f[i].position,b=f[i+1].position,c=f[i+2].position;
            auto n=glm::cross(b-a,c-a);
            if(std::abs(n.y)>.6f*glm::length(n)) lost.emplace_back(e,(a+b+c)/3.f);
        }
    }
};

namespace {

constexpr glm::vec3 kParkPos(0.0f, -45.0f, 0.0f);

MeshData makeCraterDiscMesh() {
    MeshData m{};
    m.name = "Destr_BulletCrater";
    m.dynamic = false;
    // Octagonal recessed bullet crater / spall disc oriented with +Y normal!
    constexpr int kSegs = 10;
    VertexGPU ctr{};
    ctr.position = {0.0f, 0.002f, 0.0f};
    ctr.normal = {0.0f, 1.0f, 0.0f};
    ctr.color = {0.18f, 0.17f, 0.16f, 1.0f};
    m.vertices.push_back(ctr);
    for (int i = 0; i < kSegs; ++i) {
        const f32 ang = (6.2831853f * i) / kSegs;
        const f32 rad = 0.72f + 0.28f * std::sin(ang * 3.0f + 0.7f);
        VertexGPU rim{};
        rim.position = {std::cos(ang) * rad, 0.004f, std::sin(ang) * rad};
        rim.normal = {0.0f, 1.0f, 0.0f};
        rim.color = {0.58f, 0.56f, 0.53f, 1.0f};
        m.vertices.push_back(rim);
    }
    for (int i = 0; i < kSegs; ++i) {
        const u32 a = 1u + static_cast<u32>(i);
        const u32 b = 1u + static_cast<u32>((i + 1) % kSegs);
        m.indices.push_back(0u);
        m.indices.push_back(b);
        m.indices.push_back(a);
    }
    computeTangents(m);
    computeBounds(m);
    return m;
}

u8 classifySurfaceMaterial(const Scene& scene, Entity e, u32& outMatId) {
    // 0 = stone/concrete/stucco, 1 = glass, 2 = metal/car, 3 = wood, 4 = tire, 5 = terracotta/ceramic
    outMatId = 0u;
    if (e == INVALID_ENTITY || !scene.registry().has<MeshRenderer>(e)) return 0u;
    const auto& mr = scene.registry().get<MeshRenderer>(e);
    outMatId = mr.materialId;
    if (mr.materialId >= scene.materials().size()) return 0u;
    const auto& mat = scene.materials()[mr.materialId];
    const std::string_view n(mat.name);
    const u32 tag = (mat.gpu.gltfAuthored >> 8u) & 0xFFu;
    if (tag == 11u || tag == 23u || mat.gpu.transmission > 0.35f ||
        n.find("Glass") != std::string_view::npos || n.find("glass") != std::string_view::npos ||
        n.find("pane") != std::string_view::npos || n.find("glazing") != std::string_view::npos ||
        n.find("DarkScreen") != std::string_view::npos || n.find("LampShade") != std::string_view::npos ||
        n.find("Lights_") != std::string_view::npos) {
        return 1u;
    }
    if (n.find("tire") != std::string_view::npos || n.find("tyre") != std::string_view::npos ||
        n.find("tread") != std::string_view::npos || n.find("rubber") != std::string_view::npos) {
        return 4u;
    }
    if (n.find("Terracotta") != std::string_view::npos || n.find("Pot") != std::string_view::npos ||
        n.find("Ceramic")!=std::string_view::npos || n.find("Porcelain")!=std::string_view::npos ||
        n.find("ceramic")!=std::string_view::npos || n.find("terracotta")!=std::string_view::npos) {
        return 5u;
    }
    if (mat.gpu.metallic > 0.35f || tag == 15u ||
        n.find("Iron") != std::string_view::npos || n.find("Steel") != std::string_view::npos ||
        n.find("Galv") != std::string_view::npos || n.find("Alum") != std::string_view::npos ||
        n.find("Bronze") != std::string_view::npos || n.find("Brass") != std::string_view::npos ||
        n.find("Chassis") != std::string_view::npos || n.find("Door_F") != std::string_view::npos) {
        return 2u;
    }
    if (tag == 9u || tag == 10u || tag == 16u || tag == 17u ||
        n.find("Oak") != std::string_view::npos || n.find("Cedar") != std::string_view::npos ||
        n.find("Wood") != std::string_view::npos || n.find("DoorWood") != std::string_view::npos ||
        n.find("Shaker") != std::string_view::npos || n.find("cane") != std::string_view::npos ||
        n.find("SurfBoard") != std::string_view::npos || n.find("Shingle") != std::string_view::npos) {
        return 3u;
    }
    return 0u;
}

} // namespace

f32 DestructionSystem::nextRand() {
    m_rng = m_rng * 1664525u + 1013904223u;
    return static_cast<f32>((m_rng >> 8) & 0xFFFFu) * (1.0f / 65535.0f);
}

void DestructionSystem::ensurePools(Scene& scene) {
    if (m_ready) return;

    auto makeOpaqueMat = [&](const char* name, glm::vec3 col, f32 rough, f32 metal, f32 trans = 0.0f) -> u32 {
        MaterialEntry m{};
        m.name = name;
        m.gpu.baseColor = glm::vec4(col, 1.0f);
        m.gpu.roughness = rough;
        m.gpu.metallic = metal;
        m.gpu.ior = 1.52f;
        m.gpu.transmission = trans;
        m.gpu.gltfAlphaMode = 1u; // Strictly opaque fast-path (staticAlpha=0()!)
        m.gpu.gltfAlphaFactor = 1.0f;
        m.gpu.gltfAuthored = 1u;
        return scene.addMaterial(std::move(m));
    };

    m_matHoleDark    = makeOpaqueMat("Destr_HoleStone",   {0.07f, 0.068f, 0.065f}, 0.92f, 0.0f);
    m_matHoleMetal   = makeOpaqueMat("Destr_HoleMetal",   {0.18f, 0.19f, 0.21f},   0.40f, 0.85f);
    m_matHoleWood    = makeOpaqueMat("Destr_HoleWood",    {0.24f, 0.15f, 0.08f},   0.86f, 0.0f);
    const u32 craterMeshId = scene.addMesh(makeCraterDiscMesh());

    auto createParked = [&](u32 meshId, u32 matId, bool castShadow) -> Entity {
        Entity e = scene.registry().create();
        Transform tf{};
        tf.position = kParkPos;
        tf.scale = glm::vec3(0.001f);
        scene.registry().emplace<Transform>(e, tf);
        scene.registry().emplace<PrevTransform>(e, PrevTransform{tf.matrix()});
        MeshRenderer mr{meshId, matId, true, castShadow, true, false};
        scene.registry().emplace<MeshRenderer>(e, mr);
        scene.registry().emplace<VisualEffect>(e,VisualEffect{});
        return e;
    };

    for (u32 i = 0; i < kDecalPool; ++i) {
        m_decals[i] = createParked(craterMeshId, m_matHoleDark, false);
    }
    for(auto& part:m_debris){
        MeshData m;
        m.name="Destr_SourceCut";
        m.livePrefix=0;
        m.dynamic=true;
        m.vertices.resize(3*mesh_break::triangleBudget);
        m.indices.resize(m.vertices.size());
        for(unsigned i=0;i<m.indices.size();++i) m.indices[i]=i;
        computeBounds(m);
        part.entity=createParked(scene.addMesh(std::move(m)),m_matHoleDark,true);
        scene.fragmentPool.push_back(part.entity);
    }
    m_structure=std::make_shared<StructuralWorld>();
    for(unsigned i=0;i<48;++i){
        MeshData page;
        page.name="Destr_Structure";
        page.dynamic=true;
        page.vertices.resize(3*(i<28?768:i<42?3072:i<47?12288:32768));
        page.indices.resize(page.vertices.size());
        std::iota(page.indices.begin(),page.indices.end(),0u);
        m_structure->pages.push_back({scene.addMesh(std::move(page))});
    }
    m_ready=true;
    scene.bumpTopologyVersion();
}

namespace {
std::string layoutKey(std::string name,glm::vec3 at) {
    for(int i=0;i<3;++i) name+="/"+std::to_string(std::llround(at[i]*1000.));
    return name;
}
std::string paneKey(Scene& scene,Entity e) {
    if(!scene.registry().has<MeshRenderer>(e) || !scene.registry().has<Transform>(e)) return {};
    const auto& mr=scene.registry().get<MeshRenderer>(e);
    if(mr.meshId>=scene.meshes().size() || mr.materialId>=scene.materials().size()) return {};
    const auto& mesh=scene.meshes()[mr.meshId];
    const auto m=scene.registry().get<Transform>(e).matrix();
    const glm::vec3 center=m*glm::vec4((mesh.aabbMin+mesh.aabbMax)*.5f,1);
    return layoutKey("pane/"+mesh.name+"/"+scene.materials()[mr.materialId].name,center);
}
}
bool DestructionSystem::furniture(Scene& scene,const PhysicsWorld& physics,glm::vec3 feet,glm::vec3 look,bool push,float /*dt*/){
    if(!m_structure) return false;
    auto& reg=scene.registry();
    StructuralWorld::Seat* target=nullptr;
    float best=1.72f;
    auto eye=feet+glm::vec3(0,1.12f,0);
    for(auto& seat:m_structure->seats){
        auto& mr=reg.get<MeshRenderer>(seat.entity);
        if(!mr.visible || m_structure->sites.contains(seat.entity)) continue;
        auto& mesh=scene.meshes()[mr.meshId];
        auto& tf=reg.get<Transform>(seat.entity);
        auto d=(mesh.aabbMin+mesh.aabbMax)*.5f+tf.position-eye;
        float len=glm::length(d);
        if(len<.01f || len>best || glm::dot(d,look)<.46f*len) continue;
        auto hit=physics.raycast(scene,eye,d/len,len,true,&seat.entity,1);
        if(hit.hit) continue;
        best=len;target=&seat;
    }
    if(target && push){
        look.y=0;
        target->velocity=look*(1.8f/std::max(.2f,glm::length(look)));
    }
    return target!=nullptr;
}

bool DestructionSystem::damageSurface(Scene& scene,Entity e,glm::vec3 point,glm::vec3 normal,glm::vec3 impulse,float energy){
    auto& r=scene.registry();
    if(!m_structure || m_structure->queue.size()>=64 || e==INVALID_ENTITY ||
       !r.has<MeshRenderer>(e) || !r.has<Transform>(e) || r.has<VisualEffect>(e) || r.has<RigidBody>(e) || r.has<ClothBody>(e) || r.has<SkinnedMesh>(e) ||
       scene.isInteractiveDoorEntity(e) || isPoolEntity(e) || !(glm::length(normal)>.01f)) return false;
    auto& w=*m_structure;
    const auto& mr=r.get<MeshRenderer>(e);
    if(!mr.visible || mr.meshId>=scene.meshes().size() || mr.materialId>=scene.materials().size()) return false;
    auto& src=scene.meshes()[mr.meshId];
    if(!w.sites.contains(e)){
        if(src.dynamic || src.indices.empty() || src.indices.size()>32768*3 ||
           src.name.starts_with("G | Formation") || src.name.starts_with("G | Corner grade") ||
           src.name.find("Courtyard sod")!=std::string::npos || std::abs(glm::determinant(r.get<Transform>(e).matrix()))<1e-12f) return false;
        auto& s=w.sites[e];
        s.key=paneKey(scene,e);
        s.original=mr.meshId;
        s.material=mr.materialId;
        s.center=point;
    }
    auto& s=w.sites.at(e);
    u32 mat;
    const auto kind=classifySurfaceMaterial(scene,e,mat);
    auto type=structure::classify(scene.meshes()[s.original].name+" "+scene.materials()[mat].name,kind);
    const auto layer=structure::properties(type);
    float scale=std::clamp(energy,.5f,5.f);
    w.queue.push_back({e,{point,glm::normalize(normal),layer.radius*scale,layer.depth*scale,type},impulse});
    return true;
}

void DestructionSystem::advanceDamage(Scene& scene,bool wait){
    auto& w=*m_structure;
    auto& reg=scene.registry();
    auto install=[&](Entity e,StructuralWorld::Site& s,const mesh_break::Soup& faces){
        auto& mr=reg.get<MeshRenderer>(e);
        int next=-1;
        if(!faces.empty()){
            for(int pass=0;pass<2 && next<0;++pass)
                for(int i=0;i<int(w.pages.size());++i){
                    auto& p=w.pages[i];
                    if(scene.meshes()[p.id].vertices.size()<faces.size()) continue;
                    if(p.owner!=INVALID_ENTITY && p.owner!=e){
                        if(!pass) continue;
                        auto& old=w.sites.at(p.owner);
                        if(glm::distance(old.center,m_focus)<65.f || glm::distance(old.center,m_focus)<=glm::distance(s.center,m_focus)) continue;
                        reg.get<MeshRenderer>(p.owner).meshId=old.original;
                        old.slot=-1;
                    }
                    next=i;
                    break;
                }
            if(next<0) return false;
            auto& p=w.pages[next];
            auto& m=scene.meshes()[p.id];
            const auto model=reg.get<Transform>(e).matrix(),inv=glm::inverse(model);
            for(size_t i=0;i<faces.size();++i){
                auto& a=m.vertices[i];
                a=faces[i];
                a.position=glm::vec3(inv*glm::vec4(a.position,1));
                const auto n=glm::transpose(glm::mat3(model))*a.normal;
                if(glm::dot(n,n)>1e-12f) a.normal=glm::normalize(n);
                const auto t=glm::mat3(inv)*glm::vec3(a.tangent);
                if(glm::dot(t,t)>1e-12f) a.tangent=glm::vec4(glm::normalize(t),a.tangent.w);
            }
            std::fill(m.vertices.begin()+faces.size(),m.vertices.end(),m.vertices.front());
            m.cutTriangles=u32(faces.size()/3);
            ++m.cutRevision;
            computeBounds(m);
            m.gpuDirty=m.resetPrevVb=true;
            mr.meshId=p.id;
            p.owner=e;
        }
        if(s.slot>=0 && s.slot!=next) w.pages[s.slot].owner=INVALID_ENTITY;
        s.slot=next;
        s.gone=faces.empty();
        mr.visible=!s.gone;
        scene.bumpTransformVersion();
        scene.bumpVisualVersion();
        return true;
    };

    if(w.streamCountdown<=0){
        w.streamCountdown=.3f;
        for(auto& [e,s]:w.sites)
            if(!s.gone && s.slot<0 && !s.faces.empty() && glm::distance(s.center,m_focus)<50.f && reg.has<MeshRenderer>(e))
                install(e,s,s.faces);
    }
    while(!w.queue.empty()){
        auto ev=w.queue.front();
        auto& s=w.sites.at(ev.entity);
        if(!w.job.valid()){
            if(s.gone || !reg.has<MeshRenderer>(ev.entity) || !reg.has<Transform>(ev.entity)){w.queue.pop_front();continue;}
            auto faces=s.faces.empty()?mesh_break::worldSoup(scene.meshes()[s.original],reg.get<Transform>(ev.entity).matrix()):s.faces;
            w.job=std::async(std::launch::async|std::launch::deferred,[src=std::move(faces),c=ev.cut]{return structure::cutSurface(src,c);});
        }
        if(!wait && w.job.wait_for(std::chrono::seconds(0))==std::future_status::timeout) return;
        auto result=w.job.get();
        w.queue.pop_front();
        if(!result.changed || !reg.has<MeshRenderer>(ev.entity)) continue;
        if(!install(ev.entity,s,result.remainder)){
            if(!ev.replay) continue;
            if(s.slot>=0){
                w.pages[s.slot].owner=INVALID_ENTITY;
                s.slot=-1;
                reg.get<MeshRenderer>(ev.entity).meshId=s.original;
                scene.bumpTransformVersion();
            }
        }
        s.faces=std::move(result.remainder);
        s.history.push_back(ev.cut);
        if(!ev.replay){
            if(std::abs(ev.cut.normal.y)>.6f && w.lost.size()<192)
                w.lost.emplace_back(ev.entity,ev.cut.point);
            if(s.gone) w.sever(ev.entity);
            w.lostSupport(ev.entity,result.removed);
            for(auto& island:result.unsupported) w.lostSupport(ev.entity,island);
            auto layer=structure::properties(ev.cut.material);
            std::vector<mesh_break::Soup> chunks;
            auto add=[&](const mesh_break::Soup& soup){
                for(size_t i=0;i<soup.size();i+=3*mesh_break::triangleBudget)
                    chunks.emplace_back(soup.begin()+i,soup.begin()+std::min(soup.size(),i+3*mesh_break::triangleBudget));
            };
            for(auto& island:result.unsupported) add(island);
            mesh_break::Soup a,b;
            auto axis=glm::normalize(glm::cross(ev.cut.normal,std::abs(ev.cut.normal.y)>.9f?glm::vec3(1,0,0):glm::vec3(0,1,0)));
            mesh_break::bisect(result.removed,ev.cut.point,axis,a,b);
            if(a.empty() || b.empty()) add(result.removed);
            else {add(a);add(b);}
            emitPieces(scene,chunks,s.material,ev.cut.point,ev.impulse,{},layer.density,layer.rebound,layer.friction);
        }
        if(!wait) return;
    }
}
void DestructionSystem::finishDamage(Scene& scene){
    if(m_structure) advanceDamage(scene,true);
}
bool DestructionSystem::saveLayout(Scene& scene) const {
    street_save::Layout entries;
    for(const auto& d:scene.interactiveDoors()) {
        const auto key=layoutKey("door/"+d.label,d.pivotWorld);
        if(!entries.emplace(key,street_save::State{d.target01>.5f,d.maxOpenAngleRad<0,d.glassBroken}).second)
            return false;
    }
    for(const auto& pane:m_broken) if(pane.door<0) {
        const auto key=paneKey(scene,pane.entity);
        if(key.empty() || !entries.emplace(key,street_save::State{false,false,true}).second) return false;
    }
    if(m_structure) for(auto& seat:m_structure->seats){
        auto p=scene.registry().get<Transform>(seat.entity).position-seat.home;
        std::ostringstream row;
        row.imbue(std::locale::classic());
        row<<"move/"<<std::setprecision(9)<<p.x<<" "<<p.z<<" "<<std::quoted(seat.key);
        entries.emplace(row.str(),street_save::State{});
    }
    if(m_structure) for(auto& [e,s]:m_structure->sites){
        unsigned i=0;
        for(auto& c:s.history){
            std::ostringstream os;
            os.imbue(std::locale::classic());
            os<<"cut/"<<std::setw(6)<<std::setfill('0')<<i++<<" "<<std::setprecision(9)
              <<c.point.x<<" "<<c.point.y<<" "<<c.point.z<<" "<<c.normal.x<<" "<<c.normal.y<<" "<<c.normal.z
              <<" "<<c.radius<<" "<<c.depth<<" "<<int(c.material)<<" "<<std::quoted(s.key);
            if(os.str().size()>1024 || !entries.emplace(os.str(),street_save::State{}).second) return false;
        }
    }
    // Embed exact settled triangles in the same atomic layout. Keep the
    // largest loads first and leave room for all edits and authored doors.
    std::vector<const FlyingPiece*> rubble;
    for(auto& p:m_debris) if(p.active && p.resting) rubble.push_back(&p);
    std::stable_sort(rubble.begin(),rubble.end(),[](auto a,auto b){return a->mass>b->mass;});
    int group=0;
    for(auto p:rubble){
        auto mr=scene.registry().get<MeshRenderer>(p->entity);
        if(entries.size()+1+(p->count+5)/6>4096 || mr.materialId>=scene.materials().size()) continue;
        auto& m=scene.meshes()[mr.meshId];
        std::string prefix="rubble/"+std::to_string(group++)+"/";
        std::ostringstream desc;
        desc.imbue(std::locale::classic());
        desc<<prefix<<"pose "<<std::setprecision(9)<<p->count<<" "<<p->pos.x<<" "<<p->pos.y<<" "<<p->pos.z<<" "
            <<p->orientation.w<<" "<<p->orientation.x<<" "<<p->orientation.y<<" "<<p->orientation.z<<" "
            <<p->restHeight<<" "<<p->mass<<" "<<p->restitution<<" "<<p->tangentRetention<<" "<<std::quoted(scene.materials()[mr.materialId].name);
        if(desc.str().size()>1024) continue;
        entries.emplace(desc.str(),street_save::State{});
        for(unsigned i=0;i<p->count;i+=6){
            std::string row=prefix+std::to_string(i)+" ";
            auto bytes=reinterpret_cast<const unsigned char*>(m.vertices.data()+i);
            for(size_t j=0;j<sizeof(VertexGPU)*std::min(6u,p->count-i);++j){
                constexpr char digits[]="0123456789abcdef";
                row+=digits[bytes[j]>>4];row+=digits[bytes[j]&15];
            }
            entries.emplace(row,street_save::State{});
        }
    }
    return street_save::write(street_save::path(),entries);
}
void DestructionSystem::beginLayout(Scene& scene) {
    if(m_structure){
        auto& seats=m_structure->seats;
        seats.clear();
        m_structure->graph(scene);
        m_structure->vehicleCuts.clear();
        m_structure->faceOrder.clear();
        m_structure->cutBytes=0;
        auto& reg=scene.registry();
        // Cover unique parts before spending the remaining budget on side hits.
        std::vector<u32> parts;
        for(auto e:reg.view<MeshRenderer>()){
            auto id=reg.get<MeshRenderer>(e).meshId;
            if(id<scene.meshes().size() && reg.has<RigidBody>(e))parts.push_back(id);
            if(id<scene.meshes().size() && scene.meshes()[id].name.starts_with("IV2_Move_Chair"))
                seats.push_back({e,reg.get<Transform>(e).position,{},paneKey(scene,e)});
        }
        std::sort(parts.begin(),parts.end());
        parts.erase(std::unique(parts.begin(),parts.end()),parts.end());
        for(int pass=0;pass<3;++pass)
            for(auto id:parts)m_structure->prepareGlazing(id,scene.meshes()[id],pass);
        size_t covered=0;
        for(auto& pair:m_structure->vehicleCuts)covered+=!pair.second.empty();
        AETHER_INFO("Destruction","Prepared %zu/%zu rigid glass and light meshes (%zu bytes of cuts)",
            covered,m_structure->vehicleCuts.size(),m_structure->cutBytes);
    }
    m_editorDoors.clear();
    for(const auto& d:scene.interactiveDoors())
        m_editorDoors.push_back({d.open01,d.target01,d.maxOpenAngleRad});
    const auto file=street_save::path();
    if(file.empty()) return;
    std::error_code error;
    if(std::filesystem::file_size(file,error)>8*1024*1024 || error) return;
    std::ifstream input(file);
    street_save::Layout entries;
    if(!input || !street_save::read(input,entries)) return;
    auto hide=[&](Entity e,int door) {
        if(!scene.registry().has<MeshRenderer>(e)) return;
        auto& mr=scene.registry().get<MeshRenderer>(e);
        if(!mr.visible) return;
        m_broken.push_back({e,door,bool(mr.visible),bool(mr.primaryVisible),
                            bool(mr.secondaryVisible),bool(mr.castShadows)});
        mr.visible=mr.primaryVisible=mr.secondaryVisible=mr.castShadows=false;
        if(door>=0) scene.interactiveDoors()[door].glassBroken=true;
    };
    for(size_t i=0;i<scene.interactiveDoors().size();++i) {
        auto& door=scene.interactiveDoors()[i];
        auto it=entries.find(layoutKey("door/"+door.label,door.pivotWorld));
        if(it==entries.end()) continue;
        const auto& value=it->second;
        if(door.open01<.001f) door.maxOpenAngleRad=std::abs(door.maxOpenAngleRad)*(value.reverse?-1.f:1.f);
        // Animate through the usual occupant checks instead of snapping onto a player.
        door.target01=value.open?1.f:0.f;
        if(value.broken && door.glassSubEntryIdx<door.prop.entries.size())
            hide(door.prop.entries[door.glassSubEntryIdx].entity,int(i));
    }
    if(m_structure) for(auto& seat:m_structure->seats){
        for(auto it=entries.lower_bound("move/");it!=entries.end() && it->first.starts_with("move/");++it){
            std::istringstream row(it->first.substr(5));
            row.imbue(std::locale::classic());
            std::string key;
            float x,z;
            if(row>>x>>z>>std::quoted(key) && key==seat.key && std::hypot(x,z)<12){
                auto& tf=scene.registry().get<Transform>(seat.entity);
                tf.position=seat.home+glm::vec3(x,0,z);
                scene.registry().get<PrevTransform>(seat.entity).matrix=tf.matrix();
            }
        }
    }
    auto cuts=entries.lower_bound("cut/");
    if(m_structure && cuts!=entries.end() && cuts->first.starts_with("cut/")){
        std::map<std::string,Entity> keys;
        for(auto e:scene.registry().view<MeshRenderer>()){
            auto key=paneKey(scene,e);
            if(!keys.emplace(key,e).second) keys[key]=INVALID_ENTITY;
        }
        for(;cuts!=entries.end() && cuts->first.starts_with("cut/");++cuts){
            std::istringstream is(cuts->first.substr(4));
            is.imbue(std::locale::classic());
            unsigned i,type;
            structure::Cut c;
            std::string key;
            if(!(is>>i>>c.point.x>>c.point.y>>c.point.z>>c.normal.x>>c.normal.y>>c.normal.z>>c.radius>>c.depth>>type>>std::quoted(key))
               || type>7 || !(c.radius>.001f && c.radius<=2 && c.depth>.001f && c.depth<=2 && glm::length(c.point)<10000 &&
                    std::abs(glm::length(c.normal)-1.f)<.001f) || !keys.contains(key)) continue;
            auto e=keys.at(key);
            if(!damageSurface(scene,e,c.point,c.normal,{})) continue;
            c.material=structure::Substance(type);
            m_structure->queue.back()={e,c,{},true};
            if(m_structure->queue.size()==64) finishDamage(scene);
        }
        finishDamage(scene);
    }
    auto first=entries.lower_bound("pane/");
    if(first!=entries.end() && first->first.starts_with("pane/")){
        std::map<std::string,Entity> matched;
        for(Entity e:scene.registry().view<MeshRenderer>()) {
            if(scene.isInteractiveDoorEntity(e) || scene.registry().has<VisualEffect>(e)) continue;
            const auto key=paneKey(scene,e);
            auto saved=entries.find(key);
            if(saved==entries.end() || !saved->second.broken) continue;
            if(!matched.emplace(key,e).second) matched[key]=INVALID_ENTITY;
        }
        for(const auto& [key,e]:matched) if(e!=INVALID_ENTITY) hide(e,-1);
    }
    for(unsigned group=0;group<kDebrisPool;++group){
        auto prefix="rubble/"+std::to_string(group)+"/";
        auto label=prefix+"pose ";
        auto saved=entries.lower_bound(label);
        if(saved==entries.end() || !saved->first.starts_with(label)) continue;
        std::istringstream desc(saved->first.substr(label.size()));
        desc.imbue(std::locale::classic());
        FlyingPiece p{};
        std::string material;
        if(!(desc>>p.count>>p.pos.x>>p.pos.y>>p.pos.z>>p.orientation.w>>p.orientation.x>>p.orientation.y>>p.orientation.z
             >>p.restHeight>>p.mass>>p.restitution>>p.tangentRetention>>std::quoted(material)) ||
           !(p.count && p.count%3==0 && p.count<=mesh_break::triangleBudget*3 && glm::length(p.pos)<10000 &&
             std::abs(glm::length(p.orientation)-1)<.001f && p.restHeight>=0 && p.restHeight<100 &&
             p.mass>=.008f && p.mass<=200 && p.restitution>=0 && p.restitution<1 && p.tangentRetention>=0 && p.tangentRetention<=1)) continue;
        auto mat=std::find_if(scene.materials().begin(),scene.materials().end(),[&](auto& m){return m.name==material;});
        if(mat==scene.materials().end()) continue;
        mesh_break::Soup f(p.count);
        bool valid=true;
        for(unsigned i=0;i<p.count && valid;i+=6){
            auto id=prefix+std::to_string(i)+" ";
            auto it=entries.lower_bound(id);
            auto size=sizeof(VertexGPU)*std::min(6u,p.count-i);
            if(it==entries.end() || !it->first.starts_with(id) || it->first.size()!=id.size()+size*2){valid=false;break;}
            auto bytes=reinterpret_cast<unsigned char*>(f.data()+i);
            for(size_t j=0;j<size*2;++j){
                char c=it->first[id.size()+j];
                int digit=c>='0' && c<='9'?c-'0':c>='a' && c<='f'?c-'a'+10:-1;
                if(digit<0){valid=false;break;}
                if(j%2) bytes[j/2]|=digit; else bytes[j/2]=digit<<4;
            }
        }
        for(auto& x:f) valid&=glm::length(x.position)<100 && glm::length(x.normal)<10 && glm::length(x.color)<100 &&
            glm::length(x.tangent)<100 && std::abs(x.u)<1e6f && std::abs(x.v)<1e6f;
        if(!valid) continue;
        p.support.reserve(f.size());
        for(const auto& vertex:f)p.support.push_back(vertex.position);
        p.indexSupport();
        p.entity=m_debris[group].entity;
        auto& mr=scene.registry().get<MeshRenderer>(p.entity);
        mr.materialId=u32(mat-scene.materials().begin());mr.secondaryVisible=true;
        auto& mesh=scene.meshes()[mr.meshId];
        mesh.livePrefix=p.count;
        std::copy(f.begin(),f.end(),mesh.vertices.begin());
        std::fill(mesh.vertices.begin()+f.size(),mesh.vertices.end(),VertexGPU{});
        computeBounds(mesh);mesh.gpuDirty=mesh.resetPrevVb=true;
        auto extent=glm::max(mesh.aabbMax-mesh.aabbMin,glm::vec3(.004f));
        auto sq=extent*extent;
        p.invInertia=12.f/glm::vec3(sq.y+sq.z,sq.x+sq.z,sq.x+sq.y);
        p.radius=.5f*glm::length(extent);p.half=.5f*extent;
        p.active=p.resting=true;p.supportCheck=.25f;p.maxLife=12;
        mesh.cutTriangles=p.radius>.13f && p.mass>.4f?p.count/3:0;
        ++mesh.cutRevision;
        auto& tf=scene.registry().get<Transform>(p.entity);
        tf=Transform{};tf.position=p.pos;tf.rotation=p.orientation;
        scene.registry().get<PrevTransform>(p.entity).matrix=tf.matrix();
        m_debris[group]=std::move(p);
        ++scene.activeMaterialRevision;
    }
    scene.bumpTransformVersion();
    scene.bumpVisualVersion();
}

void DestructionSystem::reset(Scene& scene) {
    if (!m_ready) return;
    if(m_structure){
        auto& w=*m_structure;
        w.job={};
        w.queue.clear();
        w.lost.clear();
        w.links.clear();
        for(auto& seat:w.seats) if(scene.registry().has<Transform>(seat.entity)){
            auto& tf=scene.registry().get<Transform>(seat.entity);
            tf.position=seat.home;
            scene.registry().get<PrevTransform>(seat.entity).matrix=tf.matrix();
        }
        w.seats.clear();
        for(auto& [e,s]:w.sites) if(scene.registry().has<MeshRenderer>(e)){
            auto& mr=scene.registry().get<MeshRenderer>(e);
            mr.meshId=s.original;
            if(s.gone) mr.visible=true;
        }
        for(auto& page:w.pages) page.owner=INVALID_ENTITY;
        w.sites.clear();
        scene.bumpTransformVersion();
    }
    auto park = [&](Entity e) {
        if (e == INVALID_ENTITY || !scene.registry().has<Transform>(e)) return;
        auto& tf = scene.registry().get<Transform>(e);
        tf.position = kParkPos;
        tf.scale = glm::vec3(0.001f);
        if (scene.registry().has<PrevTransform>(e)) {
            scene.registry().get<PrevTransform>(e).matrix = tf.matrix();
        }
    };
    // Restore only state changed by this Play session. Preserve authored visibility.
    for(const auto& pane:m_broken) {
        if(!scene.registry().has<MeshRenderer>(pane.entity)) continue;
        auto& mr=scene.registry().get<MeshRenderer>(pane.entity);
        mr.visible=pane.visible;
        mr.primaryVisible=pane.primary;
        mr.secondaryVisible=pane.secondary;
        mr.castShadows=pane.shadows;
        if(pane.door>=0 && size_t(pane.door)<scene.interactiveDoors().size()){
            auto& leaf=scene.interactiveDoors()[pane.door];
            if(leaf.glassSubEntryIdx<leaf.prop.entries.size() &&
               leaf.prop.entries[leaf.glassSubEntryIdx].entity==pane.entity)
                leaf.glassBroken=false;
        }
    }
    m_broken.clear();
    auto& doors=scene.interactiveDoors();
    if(!m_editorDoors.empty() && doors.size()==m_editorDoors.size()){
        for(size_t i=0;i<doors.size();++i){
            doors[i].maxOpenAngleRad=m_editorDoors[i].angle;
            doors[i].target01=m_editorDoors[i].open;
        }
        scene.updateInteractiveDoors(0,true);
        for(size_t i=0;i<doors.size();++i) doors[i].target01=m_editorDoors[i].target;
    }
    m_editorDoors.clear();
    m_decalCursor=m_debrisCursor=0;
    for (Entity e : m_decals) park(e);
    m_parents.fill(Attachment{});
    for (auto& d : m_debris) {
        if(scene.registry().has<MeshRenderer>(d.entity))
            scene.meshes()[scene.registry().get<MeshRenderer>(d.entity).meshId].cutTriangles=0;
        if(scene.registry().has<MeshRenderer>(d.entity)){
            auto& render=scene.registry().get<MeshRenderer>(d.entity);
            render.materialId=m_matHoleDark; render.secondaryVisible=false;
        }
        d.active=false; park(d.entity);
    }
    ++scene.fragmentRevision; ++scene.activeMaterialRevision;
    scene.bumpVisualVersion();
}

bool DestructionSystem::isPoolEntity(Entity e) const {
    if (!m_ready || e == INVALID_ENTITY) return false;
    for (Entity d : m_decals) if (d == e) return true;
    for (const auto& d : m_debris) if (d.entity == e) return true;
    return false;
}

void DestructionSystem::placeImpactDecal(Scene& scene, const glm::vec3& pos, const glm::vec3& normal, u8 matKind, f32 radiusM) {
    if (!m_ready) return;
    const Entity e = m_decals[m_decalCursor % kDecalPool];
    ++m_decalCursor;
    if (!scene.registry().has<Transform>(e)) return;

    const glm::vec3 n = (glm::length(normal) > 0.1f) ? glm::normalize(normal) : glm::vec3(0.0f, 1.0f, 0.0f);
    const glm::vec3 ref = (std::abs(n.y) > 0.94f) ? glm::vec3(1.0f, 0.0f, 0.0f) : glm::vec3(0.0f, 1.0f, 0.0f);
    const glm::vec3 t = glm::normalize(glm::cross(ref, n));
    const glm::vec3 b = glm::cross(t, n);
    glm::mat3 rotM(t, n, -b);
    const glm::quat q = glm::normalize(glm::quat_cast(rotM) * glm::angleAxis(nextRand() * 6.2831853f, glm::vec3(0.0f, 1.0f, 0.0f)));

    auto& tf = scene.registry().get<Transform>(e);
    tf.position = pos + n * 0.0003f;
    tf.rotation = q;
    tf.scale = glm::vec3(radiusM, 0.12f, radiusM);
    if (scene.registry().has<PrevTransform>(e)) {
        scene.registry().get<PrevTransform>(e).matrix = tf.matrix();
    }
    if (scene.registry().has<MeshRenderer>(e)) {
        auto& mr = scene.registry().get<MeshRenderer>(e);
        mr.materialId = (matKind == 2u) ? m_matHoleMetal : ((matKind == 3u) ? m_matHoleWood : m_matHoleDark);
    }
    scene.bumpVisualVersion();
}

void DestructionSystem::disturb(const glm::vec3& origin,const glm::vec3& velocity) {
    const float speed=glm::length(velocity);
    if(speed<.5f) return;
    auto wake=[&](auto& pool) {
        for(auto& piece:pool) {
            if(!piece.active || !piece.resting) continue;
            const auto offset=piece.pos-origin;
            const float d2=glm::dot(offset,offset);
            if(d2>=1.f) continue;
            const float impulse=std::min(speed,6.f)*(1.f-d2);
            piece.vel=impulse*(.35f*velocity/speed+.24f*offset+glm::vec3(0,.45f,0));
            piece.spin=glm::cross(piece.vel,glm::vec3(0,4,0));
            // Waking a fragment does not restart its lifetime.
            piece.age=std::min(piece.age,piece.maxLife-2.f);
            piece.bounces=0;
            piece.resting=false;
        }
    };
    wake(m_debris);
}

bool DestructionSystem::fractureEntity(Scene& scene,Entity source,glm::vec3 point,
        glm::vec3 impulse,glm::vec3 inherited,bool vehicle,int door) {
    auto& reg=scene.registry();
    if(!m_ready || source==INVALID_ENTITY || !reg.has<MeshRenderer>(source) ||
       !reg.has<Transform>(source) || isPoolEntity(source)) return false;
    auto& mr=reg.get<MeshRenderer>(source);
    if(!mr.visible || mr.meshId>=scene.meshes().size()) return false;
    const auto& src=scene.meshes()[mr.meshId];
    const auto transform=reg.get<Transform>(source);
    const auto size=glm::abs(transform.scale*(src.aabbMax-src.aabbMin));
    const float largest=std::max({size.x,size.y,size.z});
    u32 mat=0;
    const auto kind=classifySurfaceMaterial(scene,source,mat);
    if(mat>=scene.materials().size() || (src.dynamic && !vehicle) ||
       (door>=0 && size_t(door)>=scene.interactiveDoors().size())) return false;
    const bool brittle=vehicle || door>=0 || kind==1 || kind==5;
    if(!vehicle && door<0) {
        if(m_structure && m_structure->sites.contains(source)) return false;
        // Never pull out a building shell, animated leaf, floor or merged facade.
        if(scene.isInteractiveDoorEntity(source) || reg.has<VisualEffect>(source) ||
           (!brittle && kind!=3 && !src.name.starts_with("IV2_Move_") && !src.name.starts_with("IV2_CoffeeTable")) || largest>(kind==1?4.5f:1.65f)) return false;
        const auto& name=src.name;
        for(auto term:{"Floor","Roof","Wall","Stair","Foundation","Deck","Ceiling","Ground","Terrain"})
            if(name.find(term)!=std::string::npos) return false;
    }
    const size_t available=std::count_if(m_debris.begin(),m_debris.end(),[](const auto& p){return !p.active || (p.resting && p.age>=2.f);});
    if(available<2 || src.indices.size()>available*3*mesh_break::triangleBudget)return false;
    std::vector<mesh_break::Soup> pieces;
    const auto startCut=street_perf::enabled?street_perf::Clock::now():street_perf::Clock::time_point{};
    if(vehicle && m_structure && !src.dynamic)
        pieces=m_structure->contactGeometry(mr.meshId,src,transform.matrix(),point,available);
    // Never stall the main thread running synchronous CSG on high-poly uncached vehicle meshes
    // (e.g. Lights_Head__0_lens took 32 ms inline). Allow inline split only on compact meshes <= 600 tris;
    // otherwise synthesize lightweight physical shatter shards directly from the part's bounds in <0.05 ms.
    if(pieces.empty()){
        if(vehicle && src.indices.size() > 1800u){
            const unsigned nShards = std::min<unsigned>(unsigned(available), 5u);
            const glm::mat4 world = transform.matrix();
            const glm::vec3 lo = src.aabbMin, hi = src.aabbMax;
            const glm::vec3 ext = glm::max(glm::vec3(0.02f), (hi - lo) * 0.5f);
            const glm::vec3 mid = (lo + hi) * 0.5f;
            const glm::vec3 sx = glm::vec3(world * glm::vec4(ext.x, 0, 0, 0));
            const glm::vec3 sy = glm::vec3(world * glm::vec4(0, ext.y, 0, 0));
            const glm::vec3 sz = glm::vec3(world * glm::vec4(0, 0, ext.z, 0));
            const glm::vec3 wc = glm::vec3(world * glm::vec4(mid, 1.0f));
            for(unsigned s=0; s<nShards; ++s){
                const float ang = 6.2831853f * (float(s) / float(nShards));
                const float r = 0.35f;
                const glm::vec3 c = wc + sx * (std::cos(ang) * r) + sy * (std::sin(ang) * r) + sz * (s & 1u ? 0.15f : -0.15f);
                const glm::vec3 u = glm::normalize(sx + glm::vec3(1e-5f)) * std::clamp(glm::length(sx) * 0.42f, 0.018f, 0.09f);
                const glm::vec3 v = glm::normalize(sy + glm::vec3(0,1e-5f,0)) * std::clamp(glm::length(sy) * 0.42f, 0.018f, 0.09f);
                const glm::vec3 n = glm::normalize(glm::cross(u, v) + glm::vec3(0,0,1e-5f));
                const glm::vec3 th = n * 0.004f;
                mesh_break::Soup soup;
                auto addTri=[&](glm::vec3 a, glm::vec3 b, glm::vec3 d, glm::vec3 fn){
                    VertexGPU va{}, vb{}, vd{};
                    va.position=a; vb.position=b; vd.position=d;
                    va.normal=vb.normal=vd.normal=fn;
                    soup.push_back(va); soup.push_back(vb); soup.push_back(vd);
                };
                const glm::vec3 p0 = c - u - v, p1 = c + u - v * 0.4f, p2 = c + u * 0.3f + v, p3 = c - u * 0.6f + v * 0.7f;
                addTri(p0+th, p1+th, p2+th, n); addTri(p0+th, p2+th, p3+th, n);
                addTri(p0-th, p2-th, p1-th, -n); addTri(p0-th, p3-th, p2-th, -n);
                pieces.push_back(std::move(soup));
            }
        } else {
            const auto target=std::min<unsigned>(unsigned(available),vehicle?6:brittle?10:5);
            pieces=mesh_break::split(src,transform.matrix(),point,target);
        }
    }
    const auto finishCut=street_perf::enabled?street_perf::Clock::now():street_perf::Clock::time_point{};
    if(street_perf::enabled && vehicle){
        street_perf::append("cutPrep",street_perf::elapsed(startCut,finishCut));
        if(street_perf::elapsed(startCut,finishCut)>2.)
            AETHER_INFO("CutTime","%s %zu slots, %zu parts, %.3f ms",src.name.c_str(),size_t(available),pieces.size(),street_perf::elapsed(startCut,finishCut));
    }
    if(pieces.empty() || pieces.size()>available) return false;
    // All cuts were validated before changing visibility or overwriting a slot.
    if(!vehicle) {
        m_broken.push_back({source,door,mr.visible,mr.primaryVisible,mr.secondaryVisible,mr.castShadows});
        if(door>=0) scene.interactiveDoors()[door].glassBroken=true;
        mr.primaryVisible=mr.secondaryVisible=mr.castShadows=false;
    }
    mr.visible=false;
    if(!vehicle){
        scene.bumpTransformVersion();
        if(door<0 && m_structure) m_structure->sever(source);
        if(door<0 && m_structure) for(auto& piece:pieces) m_structure->lostSupport(source,piece);
    }
    const auto layer=structure::properties(structure::classify(scene.materials()[mat].name,kind));
    emitPieces(scene,pieces,mat,point,impulse,inherited,layer.density,layer.rebound,layer.friction);
    if(street_perf::enabled && vehicle)street_perf::append("spawnPieces",street_perf::elapsed(finishCut,street_perf::Clock::now()));
    scene.bumpVisualVersion();
    return true;
}

void DestructionSystem::emitPieces(Scene& scene,std::vector<mesh_break::Soup>& pieces,u32 mat,
    glm::vec3 point,glm::vec3 impulse,glm::vec3 inherited,float density,float rebound,float friction){
    auto& reg=scene.registry();
    // Reserve in source order, including recycled slots. Workers never
    // access the registry, allocate a slot or bump shared version counters.
    struct Build { mesh_break::Soup* source; FlyingPiece* part; MeshData* mesh; Transform* tf; PrevTransform* prev; };
    std::array<Build,kDebrisPool> jobs;
    size_t count=0;
    for(auto& soup:pieces){
        if(soup.empty() || soup.size()>mesh_break::triangleBudget*3) continue;
        unsigned chosen=kDebrisPool;
        for(unsigned i=0;i<kDebrisPool;++i){
            auto idx=(m_debrisCursor+i)%kDebrisPool;
            auto& p=m_debris[idx];
            if(!p.active){chosen=idx;break;}
            if(p.resting && p.age>=2.f && (chosen==kDebrisPool || p.age>m_debris[chosen].age)) chosen=idx;
        }
        if(chosen==kDebrisPool) break;
        m_debrisCursor=(chosen+1)%kDebrisPool;
        auto& part=m_debris[chosen];
        const Entity e=part.entity;
        part=FlyingPiece{};
        part.entity=e;
        auto& render=reg.get<MeshRenderer>(e);
        render.materialId=mat;
        render.secondaryVisible=true;
        auto& mesh=scene.meshes()[render.meshId];
        if(mesh.cutTriangles){
            mesh.cutTriangles=0; ++mesh.cutRevision;
            ++scene.fragmentRevision;
        }
        part.active=true;
        jobs[count++]={&soup,&part,&mesh,&reg.get<Transform>(e),&reg.get<PrevTransform>(e)};
    }
    auto build=[&](const Build& job){
        auto& soup=*job.source;
        auto& part=*job.part;
        auto& mesh=*job.mesh;
        const mesh_break::Bounds bounds(soup);
        const auto extent=glm::max(bounds.hi-bounds.lo,glm::vec3(.004f));
        const auto sq=extent*extent;
        part.pos=bounds.center();
        part.half=extent*.5f;
        double volume=0,area=0;
        for(size_t i=0;i<soup.size();i+=3){
            auto a=soup[i].position-part.pos,b=soup[i+1].position-part.pos,c=soup[i+2].position-part.pos;
            volume+=glm::dot(a,glm::cross(b,c))/6.;
            area+=glm::length(glm::cross(b-a,c-a))*.5;
        }
        part.mass=std::clamp(float(std::max(std::abs(volume),area*.004)*density),.008f,200.f);
        part.radius=.5f*glm::length(extent);
        part.invInertia=12.f/glm::vec3(sq.y+sq.z,sq.x+sq.z,sq.x+sq.y);
        part.count=unsigned(soup.size());
        part.support.reserve(soup.size());
        for(auto& v:soup){v.position-=part.pos;part.support.push_back(v.position);}
        std::sort(part.support.begin(),part.support.end(),[](auto a,auto b){
            return a.x!=b.x?a.x<b.x:a.y!=b.y?a.y<b.y:a.z<b.z;
        });
        part.support.erase(std::unique(part.support.begin(),part.support.end()),part.support.end());
        part.indexSupport();
        std::copy(soup.begin(),soup.end(),mesh.vertices.begin());
        // Zero-area tail keeps the Vulkan BLAS primitive count invariant.
        if(mesh.livePrefix>part.count)
            std::fill(mesh.vertices.begin()+part.count,mesh.vertices.begin()+std::min<size_t>(mesh.livePrefix,mesh.vertices.size()),VertexGPU{});
        mesh.livePrefix=part.count;
        mesh.aabbMin=bounds.lo-part.pos;
        mesh.aabbMax=bounds.hi-part.pos;
        mesh.gpuDirty=mesh.resetPrevVb=true;
        const auto arm=glm::clamp(point-part.pos,-extent*.5f,extent*.5f);
        const auto offset=part.pos-point;
        const float attenuation=1.f/(1.f+4.f*glm::dot(offset,offset));
        const auto dv=(impulse-1.6f*arm)*attenuation/std::sqrt(std::max(.45f,part.mass));
        part.vel=inherited+dv;
        part.spin=glm::cross(arm,dv)*part.invInertia;
        part.spin*=std::min(1.f,24.f/std::max(.01f,glm::length(part.spin)));
        part.active=part.fresh=true;
        part.restitution=rebound;
        part.tangentRetention=1.f-.64f*friction;
        part.maxLife=12;
        auto& tf=*job.tf;
        tf=Transform{};
        tf.position=part.pos;
        job.prev->matrix=tf.matrix();
    };
    static const bool linear=std::getenv("IV_LINEAR_DEBRIS")!=nullptr;
    bool independent=!linear && count>=4;
    for(size_t i=1;independent && i<count;++i)for(size_t j=0;j<i;++j)
        if(jobs[i].mesh==jobs[j].mesh || jobs[i].tf==jobs[j].tf)independent=false;
    if(independent)std::for_each(std::execution::par,jobs.begin(),jobs.begin()+count,build);
    else std::for_each(jobs.begin(),jobs.begin()+count,build);
    ++scene.activeMaterialRevision;
    disturb(point,impulse);
    scene.bumpVisualVersion();
}

void DestructionSystem::onBulletHit(Scene& scene,
                                    const PhysicsWorld& physics,
                                    WeaponAudioEngine& audio,
                                    const PhysicsRayHit& hit,
                                    const glm::vec3& rayDir,
                                    u8 weaponType,
                                    VehicleManager* /*vehicles*/) {
    if (!m_ready || !hit.hit) return;

    u32 matId = 0u;
    Entity surface=hit.entity;
    bool pane=false;
    if(hit.doorIndex>=0 && size_t(hit.doorIndex)<scene.interactiveDoors().size()){
        auto& door=scene.interactiveDoors()[hit.doorIndex];
        if(door.glassSubEntryIdx<door.prop.entries.size() && door.prop.entries[door.glassSubEntryIdx].entity==surface){
            if(door.glassBroken) return;
            surface=door.prop.entries[door.glassSubEntryIdx].entity;
            pane=true;
        }
    }
    const u8 matKind = pane ? 1u : classifySurfaceMaterial(scene, surface, matId);
    const f32 craterScale = (weaponType == 2u) ? 0.048f : ((weaponType == 3u) ? 0.032f : 0.038f);
    if(fractureEntity(scene,surface,hit.point,rayDir*2.4f,{},false,pane?hit.doorIndex:-1)){
        if(matKind==1) audio.playGlassShatter(hit.distance);
        else audio.playMaterialImpact(matKind,hit.distance);
        return;
    }
    if(hit.doorIndex<0 && damageSurface(scene,surface,hit.point,hit.normal,rayDir*2.4f)){
        audio.playMaterialImpact(matKind,hit.distance);
        return;
    }
    const auto slot=m_decalCursor%kDecalPool;
    placeImpactDecal(scene, hit.point, hit.normal, matKind, craterScale);
    auto& attachment=m_parents[slot];
    attachment={};
    if(hit.doorIndex>=0 && size_t(hit.doorIndex)<scene.interactiveDoors().size()){
        const auto inv=glm::inverse(scene.interactiveDoors()[hit.doorIndex].currentRoot);
        const auto& tf=scene.registry().get<Transform>(m_decals[slot]);
        attachment={hit.doorIndex,glm::vec3(inv*glm::vec4(tf.position,1)),glm::quat_cast(inv)*tf.rotation};
    }
    audio.playMaterialImpact(matKind, hit.distance);

}

void DestructionSystem::step(Scene& scene, const PhysicsWorld& physics, f32 dt) {
    if (!m_ready || dt <= 0) return;
    const f32 safeDt=std::min(dt,.1f);
    if(m_structure){
        m_structure->streamCountdown-=safeDt;
        advanceDamage(scene,false);
        auto& reg=scene.registry();
        for(auto& seat:m_structure->seats){
            auto e=seat.entity;
            auto& mr=reg.get<MeshRenderer>(e);
            if(!mr.visible || m_structure->sites.contains(e)) continue;
            auto& tf=reg.get<Transform>(e);
            reg.get<PrevTransform>(e).matrix=tf.matrix();
            float speed=glm::length(seat.velocity);
            if(speed<.015f) continue;
            auto dir=seat.velocity/speed;
            float travel=speed*(1-std::exp(-3.2f*safeDt))/3.2f;
            auto& m=scene.meshes()[mr.meshId];
            auto a=m.aabbMin+tf.position,b=m.aabbMax+tf.position;
            for(float x:{a.x,(a.x+b.x)*.5f,b.x}) for(float z:{a.z,(a.z+b.z)*.5f,b.z}){
                // Travel is a monotonically decreasing upper bound.
                // Once zero, neither more sweeps nor floor tests can restore it.
                if(travel<=0.f) break;
                for(float y:{a.y+.06f,a.y+.46f,b.y-.02f}){
                    auto h=physics.raycast(scene,{x,y,z},dir,travel+.014f,true,&e,1);
                    if(h.hit) travel=std::min(travel,std::max(0.f,h.distance-.014f));
                }
                if(travel<=0.f) break;
                auto floor=physics.raycast(scene,glm::vec3(x,a.y+.045f,z)+dir*travel,{0,-1,0},.11f,true,&e,1);
                if(!floor.hit || floor.normal.y<.75f) travel=0;
            }
            if(travel<=0 || glm::length(tf.position+dir*travel-seat.home)>11.8f){seat.velocity={};continue;}
            tf.position+=dir*travel;
            seat.velocity*=std::exp(-3.2f*safeDt);
            scene.bumpTransformVersion();
        }
    }
    // Query authored faces above a removed bearing surface. An alternate
    // support anywhere under the footprint keeps the dependent member fixed.
    if(m_structure){
        auto& w=*m_structure;
        auto& registry=scene.registry();
        std::set<Entity> checked;
        for(int budget=24;budget && !w.lost.empty();--budget){
            auto [base,at]=w.lost.front();
            w.lost.pop_front();
            auto h=physics.raycast(scene,at-glm::vec3(0,.025f,0),{0,1,0},.08f,true,&base,1,false,false,false);
            auto e=h.entity;
            if(!h.hit || e==INVALID_ENTITY || !registry.has<Transform>(e) || !registry.has<MeshRenderer>(e)
               || registry.has<RigidBody>(e) || registry.has<SkinnedMesh>(e) || registry.has<VisualEffect>(e)
               || scene.isInteractiveDoorEntity(e) || w.sites.contains(e) || !checked.insert(e).second) continue;
            auto& mr=registry.get<MeshRenderer>(e);
            if(!mr.visible || mr.meshId>=scene.meshes().size() || mr.materialId>=scene.materials().size()) continue;
            auto& m=scene.meshes()[mr.meshId];
            if(m.dynamic || m.indices.size()>3*4096 || m.indices.empty()) continue;
            auto faces=mesh_break::worldSoup(m,registry.get<Transform>(e).matrix());
            if(faces.empty()) continue;
            mesh_break::Bounds box(faces);
            if(std::abs(box.lo.y-at.y)>.06f || glm::length(box.hi-box.lo)>18.f) continue;
            std::map<std::pair<int,int>,glm::vec3> feet;
            for(auto& x:faces){
                auto p=x.position;
                if(p.y<box.lo.y+.04f) feet[{int(std::floor(p.x*8)),int(std::floor(p.z*8))}]=p;
            }
            if(feet.empty()) continue;
            bool supported=false;
            auto probe=[&](glm::vec3 p){
                return physics.raycast(scene,p+glm::vec3(0,.035f,0),{0,-1,0},.12f,true,&e,1,false,false,false).hit;
            };
            for(auto& [key,p]:feet) if(probe(p)){supported=true;break;}
            if(supported || probe({box.center().x,box.lo.y,box.center().z})) continue;
            u32 mat=0;
            auto kind=classifySurfaceMaterial(scene,e,mat);
            auto layer=structure::properties(structure::classify(m.name+" "+scene.materials()[mat].name,kind));

            m_broken.push_back({e,-1,mr.visible,mr.primaryVisible,mr.secondaryVisible,mr.castShadows});
            mr.visible=mr.primaryVisible=mr.secondaryVisible=mr.castShadows=false;
            std::vector<mesh_break::Soup> fallen;
            if(faces.size()<=3*mesh_break::triangleBudget) fallen.push_back(std::move(faces));
            else {
                fallen=mesh_break::split(m,registry.get<Transform>(e).matrix(),at,8);
                if(fallen.empty()){
                    auto record=m_broken.back();m_broken.pop_back();
                    mr.visible=record.visible;mr.primaryVisible=record.primary;
                    mr.secondaryVisible=record.secondary;mr.castShadows=record.shadows;
                    continue;
                }
            }
            const auto slots=std::count_if(m_debris.begin(),m_debris.end(),[](const auto& p){
                return !p.active || (p.resting && p.age>=2.f);
            });
            if(fallen.size()>size_t(slots)){
                auto record=m_broken.back();m_broken.pop_back();
                mr.visible=record.visible;mr.primaryVisible=record.primary;
                mr.secondaryVisible=record.secondary;mr.castShadows=record.shadows;
                continue;
            }
            w.sever(e);
            w.lostSupport(e,faces.empty()?fallen.front():faces);
            emitPieces(scene,fallen,mat,box.center(),{0,-.16f,0},{},layer.density,layer.rebound,layer.friction);
            scene.bumpTransformVersion();
        }
    }
    bool anyMoved = false;

    for(size_t i=0;i<m_parents.size();++i){
        const auto& a=m_parents[i];
        if(a.door<0 || size_t(a.door)>=scene.interactiveDoors().size()) continue;
        const auto& root=scene.interactiveDoors()[a.door].currentRoot;
        auto& tf=scene.registry().get<Transform>(m_decals[i]);
        const auto old=tf.matrix();
        scene.registry().get<PrevTransform>(m_decals[i]).matrix=old;
        tf.position=glm::vec3(root*glm::vec4(a.point,1));
        tf.rotation=glm::normalize(glm::quat_cast(root)*a.orientation);
        anyMoved|=old!=tf.matrix();
    }
    for(auto& p:m_debris) {
        if(!p.active) continue;
        auto& reg=scene.registry();
        const auto& vertices=p.support;
        auto& tf=reg.get<Transform>(p.entity);
        reg.get<PrevTransform>(p.entity).matrix=tf.matrix();
        // Persistent load-bearing rubble survives save/restore. Small pieces
        // have one wall-clock lifetime, including time resting and after wake.
        p.age+=safeDt;
        if(p.age>p.maxLife && !(p.resting && p.radius>.13f && p.mass>.4f)) {
            p.active=false; tf.position=kParkPos; tf.scale=glm::vec3(.001f);
            auto& render=reg.get<MeshRenderer>(p.entity);
            render.materialId=m_matHoleDark;render.secondaryVisible=false;
            ++scene.activeMaterialRevision;
            anyMoved=true; continue;
        }
        if(p.resting){
            p.supportCheck-=safeDt;
            if(p.supportCheck>0) continue;
            p.supportCheck=.22f+nextRand()*.12f;
            auto below=physics.raycast(scene,p.pos,{0,-1,0},p.restHeight+.045f,true,&p.entity,1);
            if(below.hit && below.normal.y>.6f) continue;
            p.resting=false;
        }
        const int steps=std::clamp(int(std::ceil(safeDt*60)),1,2);
        const float h=safeDt/steps;
        for(int sub=0;sub<steps && !p.resting;++sub){
            p.vel.y-=9.81f*h;
            float omega=glm::length(p.spin);
            if(omega>.0001f) p.orientation=glm::normalize(glm::angleAxis(omega*h,p.spin/omega)*p.orientation);
            const auto delta=p.vel*h;
            float travel=glm::length(delta);
            auto dir=travel>1e-7f ? delta/travel : glm::vec3(0,-1,0);
            const float bias=.003f;
            auto hit=physics.raycast(scene,p.pos-dir*bias,dir,travel+p.radius+bias,true,&p.entity,1);
            p.pos+=delta;
            if(!hit.hit) continue;
            const glm::vec3 n=hit.normal;
            const auto localN=glm::conjugate(p.orientation)*n;
            glm::vec3 local=vertices[0];
            for(unsigned i=1;i<vertices.size();++i)
                if(glm::dot(vertices[i]-local,localN)<0) local=vertices[i];
            // A broad face should land on its contact patch, not whichever
            // corner happens to have the first index in the triangle list.
            glm::vec3 patch{};
            unsigned samples=0;
            for(unsigned i=0;i<vertices.size();++i){
                auto x=vertices[i];
                if(glm::dot(x-local,localN)<.002f){patch+=x;++samples;}
            }
            if(samples){
                auto center=patch/float(samples);
                local=center+localN*glm::dot(local-center,localN);
            }
            const auto arm=p.orientation*local;
            const float depth=glm::dot(hit.point-p.pos-arm,n);
            if(depth<0) continue;
            // Keep the next support ray outside raycast's 1 mm exclusion.
            p.pos+=n*(depth+.002f);
            const float speed=glm::dot(p.vel+glm::cross(p.spin,arm),n);
            const auto lever=glm::cross(local,localN);
            const float j=-(1.f+p.restitution)*std::min(0.f,speed)/(1+glm::dot(lever,lever*p.invInertia));
            p.vel+=n*j;
            p.spin+=p.orientation*(p.invInertia*lever*j);
            p.vel-=(p.vel-n*glm::dot(p.vel,n))*(1-p.tangentRetention);
            p.spin*=.65f;
            // Dissipate the residual normal mode under sustained support.
            // Without this, gravity at the centre and a tip impulse can keep
            // a thin piece rotating indefinitely around alternating corners.
            if(n.y>.65f){
                if(p.bounces<255) ++p.bounces;
                float down=glm::dot(p.vel,n);
                if(down<0 && (p.bounces>3 || speed>-.55f)) p.vel-=n*down;
                if(p.bounces>6 && std::abs(down)<.6f) p.spin*=.45f;
            }
            if(n.y>.65f && glm::length(p.vel)+p.radius*glm::length(p.spin)<.24f) {
                p.vel=p.spin=glm::vec3(0);
                p.restHeight=std::max(.001f,p.pos.y-hit.point.y);
                p.resting=true;
                p.supportCheck=.18f+nextRand()*.12f;
            }
        }
        tf.position=p.pos;
        tf.rotation=p.orientation;
        anyMoved=true;
    }
    auto& reg=scene.registry();
    // Broad phase on piece radii. Project the actual fragments onto
    // the two body frames and their edge cross products for narrow phase.
    auto contact=[&](FlyingPiece& a,FlyingPiece& b){
        const auto diff=b.pos-a.pos;
        if(glm::dot(diff,diff)>(a.radius+b.radius)*(a.radius+b.radius)) return;
        static const bool indexed=!std::getenv("IV_LINEAR_DEBRIS");
        static const bool verify=street_perf::enabled && std::getenv("IV_CHECK_DEBRIS");
        glm::vec3 normal{},ra{},rb{};
        float depth=1e6f;
        auto test=[&](glm::vec3 n){
            float len=glm::length(n);
            if(len<1e-5f) return true;
            n/=len;
            if(glm::dot(n,diff)<0) n=-n;
            auto la=glm::conjugate(a.orientation)*n,lb=glm::conjugate(b.orientation)*n;
            const float separation=glm::dot(diff,n);
            if(indexed && !verify && !a.support.empty() && !b.support.empty() && glm::dot(glm::abs(la),a.supportReach)+glm::dot(glm::abs(lb),b.supportReach)+.00201f<separation)
                return false;
            const auto x=a.extreme(la,indexed),y=b.extreme(-lb,indexed);
            if(verify && (x!=a.extreme(la,false) || y!=b.extreme(-lb,false)))
                throw std::logic_error("debris support changed");
            float d=glm::dot(x,la)-glm::dot(y,lb)-glm::dot(diff,n)+.002f;
            if(d<=0) return false;
            if(d<depth){depth=d;normal=n;ra=a.orientation*x;rb=b.orientation*y;}
            return true;
        };
        const auto A=glm::mat3_cast(a.orientation),B=glm::mat3_cast(b.orientation);
        if(!test(diff)) return;
        for(int i=0;i<3;++i){
            if(!test(A[i]) || !test(B[i])) return;
            for(int j=0;j<3;++j) if(!test(glm::cross(A[i],B[j]))) return;
        }
        const auto n=normal;
        float speed=glm::dot(b.vel+glm::cross(b.spin,rb)-a.vel-glm::cross(a.spin,ra),n);
        if(speed<-1.f) a.resting=b.resting=false;
        float ia=a.resting?0.f:1.f/a.mass,ib=b.resting?0.f:1.f/b.mass;
        if(ia+ib<=0) return;
        auto shift=n*(std::min(depth,.035f)*.82f/(ia+ib));
        a.pos-=ia*shift;
        b.pos+=ib*shift;
        auto lever=[](auto& p,auto r,auto axis){
            return glm::conjugate(p.orientation)*glm::cross(r,axis);
        };
        auto u=lever(a,ra,n),v=lever(b,rb,n);
        float j=-std::min(speed,0.f)*(1+std::min(a.restitution,b.restitution))/
            (ia*(1+glm::dot(u,u*a.invInertia))+ib*(1+glm::dot(v,v*b.invInertia)));
        a.vel-=n*(ia*j);
        b.vel+=n*(ib*j);
        a.spin-=a.orientation*(u*a.invInertia)*(ia*j);
        b.spin+=b.orientation*(v*b.invInertia)*(ib*j);
        auto settle=[&](FlyingPiece& top,const FlyingPiece& base,float up){
            if(!base.resting || up<.58f) return;
            top.vel*=.76f;
            top.spin*=.58f;
            if(glm::length(top.vel)+top.radius*glm::length(top.spin)<.28f){
                top.vel=top.spin=glm::vec3(0);
                top.resting=true;
                top.supportCheck=.25f;
                top.restHeight=top.radius;
            }
        };
        settle(a,b,-n.y);settle(b,a,n.y);
        reg.get<Transform>(a.entity).position=a.pos;
        reg.get<Transform>(b.entity).position=b.pos;
    };
    if(anyMoved){
        struct Interval {float lo,hi;unsigned id;};
        std::array<Interval,kDebrisPool> order{};
        unsigned count=0;
        for(unsigned i=0;i<kDebrisPool;++i){
            auto& p=m_debris[i];
            if(p.active)order[count++]={p.pos.x-p.radius,p.pos.x+p.radius,i};
        }
        std::sort(order.begin(),order.begin()+count,[](auto a,auto b){
            return a.lo==b.lo?a.id<b.id:a.lo<b.lo;
        });
        for(unsigned i=0;i<count;++i) for(unsigned j=i+1;j<count && order[j].lo<=order[i].hi;++j){
            auto& a=m_debris[order[i].id];auto& b=m_debris[order[j].id];
            if(!a.resting || !b.resting)contact(a,b);
        }
    }
    // Only substantive sleeping fragments participate in world collision.
    // Retire their live range on wake and rebuild when the slot is reused.
    bool changed=false;
    for(auto& p:m_debris){
        auto& m=scene.meshes()[reg.get<MeshRenderer>(p.entity).meshId];
        u32 live=p.active && p.resting && p.radius>.13f && p.mass>.4f ? p.count/3 : 0;
        if(m.cutTriangles==live) continue;
        m.cutTriangles=live;
        ++m.cutRevision;
        changed=true;
    }
    if(changed) ++scene.fragmentRevision;
    if (anyMoved) {
        scene.bumpVisualVersion();
    }
}

} // namespace aether
