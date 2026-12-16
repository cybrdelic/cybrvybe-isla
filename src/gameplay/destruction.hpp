#pragma once

#include "core/types.hpp"
#include "ecs/ecs.hpp"
#include "physics/physics.hpp"
#include <glm/glm.hpp>
#include <glm/gtc/quaternion.hpp>
#include <array>
#include <algorithm>
#include <memory>
#include <vector>

namespace aether {

class Scene;
class WeaponAudioEngine;
class VehicleManager;
struct StructuralWorld;

// Fixed-capacity dynamic meshes are filled with cuts of the actual source.
class DestructionSystem {
public:
    void ensurePools(Scene& scene);
    void reset(Scene& scene);
    bool saveLayout(Scene& scene) const;
    void beginLayout(Scene& scene);
    void clear() { *this = DestructionSystem{}; }

    // Trigger ballistic destruction on any raycast hit (building, glass, prop, or drivable vehicle)
    void onBulletHit(Scene& scene,
                     const PhysicsWorld& physics,
                     WeaponAudioEngine& audio,
                     const PhysicsRayHit& hit,
                     const glm::vec3& rayDir,
                     u8 weaponType,
                     VehicleManager* vehicles = nullptr);

    bool fractureEntity(Scene& scene,Entity source,glm::vec3 point,glm::vec3 impulse,
                        glm::vec3 inherited={},bool vehicle=false,int door=-1);
    void step(Scene& scene, const PhysicsWorld& physics, f32 dt);
    void focus(glm::vec3 p){m_focus=p;}
    bool damageSurface(Scene&,Entity,glm::vec3,glm::vec3,glm::vec3,float energy=1.f);
    void finishDamage(Scene&);
    bool furniture(Scene&,const PhysicsWorld&,glm::vec3,glm::vec3,bool,float);

    bool isPoolEntity(Entity e) const;

private:
    glm::vec3 m_focus{};
    std::shared_ptr<StructuralWorld> m_structure;
    void advanceDamage(Scene&,bool);
    void emitPieces(Scene&,std::vector<std::vector<VertexGPU>>&,u32,glm::vec3,glm::vec3,glm::vec3,float,float,float);
    static constexpr u32 kDecalPool  = 64u;
    static constexpr u32 kDebrisPool = 96u;

    struct FlyingPiece {
        Entity entity = INVALID_ENTITY;
        glm::vec3 pos{0.0f, -45.0f, 0.0f};
        glm::vec3 vel{0.0f};
        glm::quat orientation{1,0,0,0};
        glm::vec3 invInertia{};
        float radius{}, restHeight{}, mass=1;
        glm::vec3 half{};
        unsigned count{};
        std::vector<glm::vec3> support;
        struct Span { glm::vec3 lo,hi; };
        static constexpr unsigned blockSize=24;
        std::vector<Span> spans;
        glm::vec3 supportReach{};
        void indexSupport(){
            spans.clear();
            supportReach={};
            for(const auto& v:support)supportReach=glm::max(supportReach,glm::abs(v));
            if(support.size()<blockSize*2)return;
            for(size_t i=0;i<support.size();i+=blockSize){
                Span box{support[i],support[i]};
                for(size_t k=i+1;k<std::min(i+blockSize,support.size());++k){
                    box.lo=glm::min(box.lo,support[k]);box.hi=glm::max(box.hi,support[k]);
                }
                spans.push_back(box);
            }
        }
        glm::vec3 extreme(glm::vec3 n,bool indexed)const{
            auto best=support.front();
            if(!indexed || spans.empty()){
                for(unsigned i=1;i<support.size();++i)if(glm::dot(support[i]-best,n)>0)best=support[i];
                return best;
            }
            const auto positive=glm::greaterThan(n,glm::vec3(0));
            size_t i=0;
            for(const auto& box:spans){
                const auto bound=glm::mix(box.lo,box.hi,positive);
                const auto end=std::min(support.size(),i+blockSize);
                if(glm::dot(bound-best,n)>=-1e-6f)
                    for(size_t j=i;j<end;++j)if(glm::dot(support[j]-best,n)>0)best=support[j];
                i=end;
            }
            return best;
        }
        glm::vec3 spin{0.0f};
        float restitution=.3f, tangentRetention=.55f;
        bool resting = false;
        float supportCheck=0;
        f32 age = 0.0f;
        f32 maxLife = 6.0f;
        u8 bounces = 0;
        bool active = false;
        bool fresh = false;
    };

    void disturb(const glm::vec3& origin, const glm::vec3& velocity);
    f32 nextRand();
    void placeImpactDecal(Scene& scene, const glm::vec3& pos, const glm::vec3& normal, u8 matKind, f32 radiusM);

    struct BrokenPane {
        Entity entity;
        int door;
        bool visible, primary, secondary, shadows;
    };
    std::vector<BrokenPane> m_broken;
    struct DoorPose { float open, target, angle; };
    std::vector<DoorPose> m_editorDoors;
    bool m_ready = false;
    u32 m_rng = 0x91E10DA5u;
    u32 m_decalCursor = 0u;
    u32 m_debrisCursor = 0u;

    u32 m_matHoleDark = 0u;
    u32 m_matHoleMetal = 0u;
    u32 m_matHoleWood = 0u;

    struct Attachment { int door=-1; glm::vec3 point{}; glm::quat orientation{1,0,0,0}; };
    std::array<Attachment,kDecalPool> m_parents{};
    std::array<Entity, kDecalPool> m_decals{};
    std::array<FlyingPiece, kDebrisPool> m_debris{};
};

} // namespace aether
