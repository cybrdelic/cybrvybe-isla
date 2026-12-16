#pragma once
#include "gameplay/del_playa_route.hpp"
#include "gameplay/vehicle_sim.hpp"
#include "physics/physics.hpp"
#include "scene/gltf_loader.hpp"
#include <filesystem>
#include <glm/gtc/matrix_transform.hpp>
namespace aether {
struct StreetLife {
    struct Resident {
        u32 id,walk,idle,wave;
        glm::vec3 pos;
        float home,side,scale,yaw=0,speed=0,pause=0,cooldown=0,alarm=0,stuck=0;
        int dir=1;
        float reaction=0,sideBend=0;
        std::vector<Entity> skinEntities;
    };
    std::vector<Resident> residents;
    int lastReport=0;
    float hour=12;
    // Finite, world-occluded segment against the same upright body envelope used for walking.
    // The contact is consumed once by the nearest resident. Never move the root through a wall.
    bool contact(glm::vec3 origin,glm::vec3 direction,float& limit){
        Resident* first=nullptr;
        const float length=glm::length(direction);
        if(!(length>1.e-6f && limit>0)) return false;
        direction/=length;
        for(auto& a:residents){
            auto q=origin-a.pos;
            const float radius=.245f*a.scale, bottom=radius, top=1.76f*a.scale-radius;
            const float height=glm::clamp(q.y,bottom,top);
            auto local=q-glm::vec3(0,height,0);
            auto accept=[&](float t){if(t>=0 && t<limit){limit=t;first=&a;}};
            if(glm::dot(local,local)<=radius*radius){ accept(0);continue; }
            for(float y:{bottom,top}){
                auto delta=q-glm::vec3(0,y,0);
                float b=glm::dot(delta,direction),disc=b*b-glm::dot(delta,delta)+radius*radius;
                if(disc>=0) accept(-b-std::sqrt(disc));
            }
            glm::vec2 d(direction.x,direction.z),o(q.x,q.z);
            float aa=glm::dot(d,d),b=glm::dot(o,d),disc=b*b-aa*(glm::dot(o,o)-radius*radius);
            if(aa>1.e-9f && disc>=0){
                float t=(-b-std::sqrt(disc))/aa, y=q.y+t*direction.y;
                if(y>=bottom && y<=top) accept(t);
            }
        }
        if(!first)return false;
        first->reaction=.48f;
        first->sideBend=glm::dot(direction,glm::vec3(std::cos(first->yaw),0,-std::sin(first->yaw)));
        first->speed=first->pause=0;
        first->alarm=5;
        first->dir=first->pos.x>=origin.x?1:-1;
        return true;
    }
    void alert(glm::vec3 source) {
        for(auto& a:residents) if(glm::distance(a.pos,source)<38.f){
            a.alarm=std::max(a.alarm,4.f);
            a.dir=a.pos.x>=source.x?1:-1;
            a.pause=0;
        }
    }
    void show(Scene& s,bool visible){
        auto& r=s.registry();
        for(auto& a:residents){
            s.setCharacterVisible(a.id,visible);
            for(auto e:r.view<AnimatedNode>()){
                auto& node=r.get<AnimatedNode>(e);
                if(node.skeletonId==a.id)node.playing=visible;
            }
            for(auto e:r.view<SkinnedMesh>()){
                auto& sk=r.get<SkinnedMesh>(e);
                if(sk.skeletonId==a.id) sk.playing=visible;
            }
        }
    }
    static void place(Scene& s,Resident& a,bool prev){
        auto m=glm::rotate(glm::translate(glm::mat4(1),a.pos),a.yaw,glm::vec3(0,1,0));
        s.setCharacterRootTransform(a.id,glm::scale(m,glm::vec3(a.scale)),prev);
    }
    void start(Scene& s,const PhysicsWorld& physics,u32 player){
        if(!residents.empty()){show(s,true);return;}
        if(player>=s.skeletons().size()) return;
        auto& r=s.registry();
        std::vector<Entity> sources,attachments;
        // Load Astra 35k-tri 52-joint skinned civilian_hair_lod.glb ONCE so civilians get shoulder-conforming hair (no rigid helmet clipping!)
        Entity hairLodSrc = INVALID_ENTITY;
        const auto hairLodPath = std::filesystem::path(AETHER_SHADER_DIR).parent_path()
                               / "assets" / "isla_props" / "del_playa_kit" / "civilian_hair_lod.glb";
        if (std::filesystem::is_regular_file(hairLodPath)) {
            const auto prevSkels = s.skeletons().size();
            const auto prevMeshes = s.meshes().size();
            GltfImportOptions hOpt{};
            hOpt.bypassCooked = true;
            if (loadGltfScene(hairLodPath.string(), s, glm::vec3(0.f), 1.f, hOpt)) {
                for (auto e : r.view<SkinnedMesh>()) {
                    if (r.has<MeshRenderer>(e) && r.get<SkinnedMesh>(e).meshId >= prevMeshes) {
                        hairLodSrc = e;
                        auto& mr = r.get<MeshRenderer>(e);
                        mr.visible = mr.primaryVisible = mr.secondaryVisible = false;
                        r.get<SkinnedMesh>(e).playing = false;
                        // Calibrate VitHair material with Tag 8 Marschner/Kajiya-Kay hair sheen
                        if (mr.materialId < s.materials().size()) {
                            auto& hm = s.materials()[mr.materialId];
                            hm.gpu.roughness = 0.34f;
                            hm.gpu.metallic = 0.0f;
                            hm.gpu.gltfAuthored = (hm.gpu.gltfAuthored & 0xFFFF00FFu) | (8u << 8u);
                        }
                        break;
                    }
                }
                if (s.skeletons().size() > prevSkels) s.skeletons().resize(prevSkels);
            }
        }
        for(auto e:r.view<AnimatedNode>()) {
            if(r.has<MeshRenderer>(e) && r.get<AnimatedNode>(e).skeletonId==player) {
                const auto mid = r.get<MeshRenderer>(e).meshId;
                const std::string& mnm = (mid < s.meshes().size()) ? s.meshes()[mid].name : std::string{};
                // Skip player's rigid HeadAttach hair cards when skinned civilian_hair_lod.glb is active!
                if (hairLodSrc != INVALID_ENTITY &&
                    (mnm.find("hs_transfer") != std::string::npos || mnm.find("Hair") != std::string::npos || mnm.find("hair") != std::string::npos)) {
                    continue;
                }
                attachments.push_back(e);
            }
        }
        // A single immutable bind mesh per rigid accessory, with independent joint transforms.
        std::vector<MeshRenderer> rigid;
        for(auto e:attachments){
            auto draw=r.get<MeshRenderer>(e);
            if(s.meshes()[draw.meshId].dynamic){
                auto m=s.meshes()[draw.meshId];
                m.dynamic=false;m.deform={};m.gpuDirty=true;
                draw.meshId=s.addMesh(std::move(m));
            }
            draw.visible=draw.primaryVisible=draw.secondaryVisible=true;
            rigid.push_back(draw);
        }
        for(auto e:r.view<SkinnedMesh>())
            if(r.has<MeshRenderer>(e) && r.get<SkinnedMesh>(e).skeletonId==player) sources.push_back(e);
        if(sources.empty()) return;
        const bool eastEnabled = std::getenv("IV_ENABLE_EAST_BLOCK") != nullptr;
        constexpr float residences[]={68.f,96.f,122.f,288.f,329.f,361.f};
        const int maxResidents = eastEnabled ? 6 : 3;
        // Distinct California coastal wardrobe (ZERO blue-shirt clone matching player!)
        constexpr float shirtPal[][3]={{.56f,.24f,.18f},{.26f,.38f,.25f},{.68f,.63f,.54f},{.58f,.44f,.18f},{.48f,.24f,.30f},{.22f,.24f,.28f}};
        // VitHair albedo PNG is dark espresso (~0.02 linear), so lifted scale factors yield natural sunlit brunette/auburn/honey/chestnut hair (no plastic black shell!)
        constexpr float hairPal[][3]={{2.35f,1.72f,1.15f},{2.60f,1.45f,.92f},{2.95f,2.35f,1.48f},{1.85f,1.46f,1.12f},{2.45f,1.88f,1.32f},{2.10f,1.62f,1.22f}};
        constexpr float pantsPal[][3]={{.24f,.22f,.19f},{.16f,.19f,.26f},{.34f,.30f,.24f},{.18f,.20f,.18f},{.22f,.18f,.17f},{.15f,.16f,.20f}};
        for(int i=0;i<maxResidents;++i){
            float x=residences[i], side=(i%2?1.f:-1.f)*(i<3?6.05f:5.55f);
            auto ground=physics.raycast(s,{x,.48f,del_playa::center(x)+side},{0,-1,0},1.5f,true,nullptr,0,false,false,false,true);
            if(!ground.hit || ground.normal.y<.72f) continue;
            auto skeleton=s.skeletons()[player];
            skeleton.externalPoseMode=false;
            auto id=s.addSkeleton(std::move(skeleton));
            std::vector<Entity> mySkins;
            auto cloneSkinnedPart = [&](Entity srcE, bool isHairLod) {
                auto skin=r.get<SkinnedMesh>(srcE);
                auto draw=r.get<MeshRenderer>(srcE);
                auto mesh=s.meshes()[skin.meshId];
                mesh.deform={}; mesh.dynamic=mesh.gpuDirty=mesh.resetPrevVb=true;
                if (isHairLod) {
                    auto hmat = s.materials()[draw.materialId];
                    // CRITICAL: preserve hmat.gpu.baseColor.a (0.42f alpha cutoff in legacy gltfAlphaMode==0)!
                    const float keepA = hmat.gpu.baseColor.a;
                    hmat.gpu.baseColor = {hairPal[i % 6][0], hairPal[i % 6][1], hairPal[i % 6][2], keepA};
                    draw.materialId = s.addMaterial(std::move(hmat));
                } else if(mesh.name.find("Plane.001")!=std::string::npos || mesh.name.find("Shirt")!=std::string::npos){
                    auto cloth=s.materials()[draw.materialId];
                    const float keepA = cloth.gpu.baseColor.a;
                    cloth.gpu.baseColor={shirtPal[i%6][0],shirtPal[i%6][1],shirtPal[i%6][2],keepA};
                    draw.materialId=s.addMaterial(std::move(cloth));
                } else if(mesh.name.find("Pants")!=std::string::npos || mesh.name.find("Legging")!=std::string::npos || mesh.name.find("Short")!=std::string::npos){
                    auto pants=s.materials()[draw.materialId];
                    const float keepA = pants.gpu.baseColor.a;
                    pants.gpu.baseColor={pantsPal[i%6][0],pantsPal[i%6][1],pantsPal[i%6][2],keepA};
                    draw.materialId=s.addMaterial(std::move(pants));
                }
                mesh.name = (isHairLod ? "Del Playa resident hair " : "Del Playa resident ") + std::to_string(i);
                draw.meshId=skin.meshId=s.addMesh(std::move(mesh));
                skin.skeletonId=id; skin.playing=skin.dirty=true; skin.animTime=i*.22f;
                draw.visible=draw.primaryVisible=draw.secondaryVisible=true;
                auto copy=r.create();
                r.emplace<Transform>(copy,Transform{});
                r.emplace<PrevTransform>(copy,PrevTransform{});
                r.emplace<MeshRenderer>(copy,draw);
                r.emplace<SkinnedMesh>(copy,std::move(skin));
                mySkins.push_back(copy);
            };
            for(auto e:sources) cloneSkinnedPart(e, false);
            if(hairLodSrc != INVALID_ENTITY) cloneSkinnedPart(hairLodSrc, true);
            for(size_t j=0;j<attachments.size();++j){
                auto node=r.get<AnimatedNode>(attachments[j]);
                node.skeletonId=id;node.playing=node.dirty=true;node.animTime=i*.22f;
                auto copy=r.create();
                r.emplace<Transform>(copy,Transform{});
                r.emplace<PrevTransform>(copy,PrevTransform{});
                r.emplace<MeshRenderer>(copy,rigid[j]);
                r.emplace<AnimatedNode>(copy,std::move(node));
            }
            Resident a{id,s.findAnimationClip(id,"Walk"),s.findAnimationClip(id,"Idle"),
                       s.findAnimationClip(id,"Wave"),ground.point,x,side,.92f+.035f*(i%4)};
            a.skinEntities = std::move(mySkins);
            a.dir=i<2?1:-1; a.yaw=a.dir>0?1.393f:-1.749f; a.pause=.75f*i;
            residents.push_back(a); place(s,a,false);
            s.setCharacterAnimationState(id,a.idle);
        }
    }
    void tick(Scene& s,const PhysicsWorld& physics,VehicleManager& cars,glm::vec3 player,float dt){
        cars.walkers.clear();
        static u32 tickSeq = 0;
        ++tickSeq;
        size_t residentIdx = 0;
        for(auto& a:residents){
            const size_t ri = residentIdx++;
            auto p=a.pos;
            const float distToPlayer = glm::distance(player, p);
            auto& reg = s.registry();
            if(distToPlayer > 46.f && a.alarm <= 0.f && a.reaction <= 0.f){
                // Explicitly pause distant skinning so Vulkan BLAS refits drop to 0 beyond 46m!
                for (Entity se : a.skinEntities) {
                    if (reg.has<SkinnedMesh>(se)) reg.get<SkinnedMesh>(se).playing = false;
                }
                cars.walkers.push_back(a.pos);
                continue;
            }
            const bool doProbe = ((tickSeq + ri) % 3u) == 0u;
            const bool doAnimUpdate = (distToPlayer < 14.f) || (((tickSeq + ri) % 3u) == 0u);
            for (Entity se : a.skinEntities) {
                if (reg.has<SkinnedMesh>(se)) reg.get<SkinnedMesh>(se).playing = doAnimUpdate;
            }
            a.reaction=std::max(0.f,a.reaction-dt);
            float elapsed=.48f-a.reaction;
            float pulse=glm::smoothstep(0.f,.065f,elapsed)*glm::smoothstep(0.f,.415f,a.reaction);
            s.skeletons()[a.id].startleRadians=glm::vec2(.44f,-.28f*a.sideBend)*pulse;
            a.pause=std::max(0.f,a.pause-dt);
            a.cooldown=std::max(0.f,a.cooldown-dt);
            a.alarm=std::max(0.f,a.alarm-dt);
            for(auto& v:cars.vehicles()){
                glm::vec2 d(p.x-v.x,p.z-v.z),f(std::sin(v.yaw),std::cos(v.yaw));
                float t=glm::clamp(glm::dot(d,f)*v.vz/(v.vz*v.vz+.01f),0.f,1.3f);
                if((std::abs(v.vz)>.6f && glm::length(d-f*v.vz*t)<2.8f) || (v.hornCooldown>0 && glm::length(d)<10.f))
                    a.alarm=std::max(a.alarm,1.7f);
            }
            float shift=std::fmod(a.home*.073f,2.5f);
            bool home=hour<6.5f+shift || hour>=19.5f+shift || cars.roadWetness>.55f;
            float goal=home?a.home:a.home+(a.dir>0?1:-1)*(hour<12?12.f:hour<17?8.f:15.f);
            if(a.alarm>0)goal=p.x+4.f*a.dir;
            if(std::abs(goal-p.x)<.23f && !home && a.pause<=0){
                a.dir=-a.dir; a.pause=4.f+a.scale*3;
            }
            if(glm::distance(player,p)<3 && a.cooldown==0 && a.alarm==0){
                a.cooldown=14; a.pause=1.85f;
            }
            bool greet=a.cooldown>12.15f && a.alarm==0;
            bool walk=a.alarm>0 || (a.pause<=0 && std::abs(goal-p.x)>.22f);
            glm::vec3 dir(goal>p.x?1.f:-1.f,0,0);
            dir.z=del_playa::slope(p.x)*dir.x+glm::clamp(del_playa::center(p.x)+a.side-p.z,-.6f,.6f);
            if(a.alarm>0) dir.z+=a.side>0?.42f:-.42f;
            dir=glm::normalize(dir);
            if(greet || walk){
                auto face=greet?player-p:dir;
                float turn=std::remainder(std::atan2(face.x,face.z)-a.yaw,6.2831853f);
                a.yaw+=glm::clamp(turn,-5*dt,5*dt);
                if(std::abs(turn)>1) walk=false;
            }
            if(a.reaction>.24f)walk=false;
            float target=walk?(a.alarm>0?2.35f:1.29f*a.scale):0;
            a.speed+=glm::clamp(target-a.speed,-6*dt,3*dt);
            auto next=p+dir*(dt*a.speed);
            auto blocked=[&](glm::vec3 q){return glm::distance(next,q)<.81f && glm::distance(next,q)<glm::distance(p,q);};
            bool stop=blocked(player);
            for(auto& b:residents) if(a.id!=b.id && blocked(b.pos)) stop=true;
            if(a.speed>.001f){
                if(doProbe){
                    auto hit=physics.raycast(s,next+glm::vec3(0,.28f,0),{0,-1,0},.6f,true,nullptr,0,false,false,false,true);
                    auto eye=p+glm::vec3(0,1,0);
                    if(stop || !hit.hit || hit.normal.y<.72f || std::abs(hit.point.y-p.y)>.225f ||
                       physics.sweepCamera(s,eye,eye+dir*(.08f+a.speed*dt),.24f).hit){
                        a.speed=0;
                        if((a.stuck+=dt*3.f)>.8f){a.dir=-a.dir; a.pause=1; a.stuck=0;}
                    }else{a.pos=hit.point; a.stuck=0;}
                } else if(!stop){
                    a.pos.x=next.x; a.pos.z=next.z;
                } else {
                    a.speed=0;
                }
            }
            if(doAnimUpdate){
                s.setCharacterAnimationState(a.id,greet?a.wave:a.speed>.1f?a.walk:a.idle,
                    a.speed>.1f?glm::clamp(a.speed/(1.29f*a.scale),.55f,1.85f):1,.19f);
                place(s,a,true);
            }
            cars.walkers.push_back(a.pos);
        }
    }
};
}
