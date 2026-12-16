#include "scene/isla_vista/module.hpp"
#include "gameplay/vehicle_sim.hpp"
#include "physics/physics.hpp"
#include "gameplay/destruction.hpp"
#include <filesystem>
#include <fstream>
#include <cstdio>
#include <memory>
using namespace aether;
int main(){
    std::setvbuf(stdout,nullptr,_IONBF,0);
    auto sc=std::make_unique<Scene>();sc->clear();
    isla_vista::load(*sc);
    std::filesystem::create_directories("out/district");
    std::ofstream out("out/district/check.tri",std::ios::binary);
    auto& reg=sc->registry();
    auto phys=std::make_unique<PhysicsWorld>();
    int count=0,failed=0;
    for(auto& d:sc->interactiveDoors()) if((d.label.ends_with(" Del Playa")||d.label.ends_with(" El Nido")||d.label.ends_with(" Sabado Tarde")||d.label.ends_with(" El Embarcadero")||d.label.ends_with(" balcony"))){
        ++count;
        if(d.label.ends_with(" balcony")){
            if(d.glassSubEntryIdx>=d.prop.entries.size() ||
               glm::length(d.paneOpening-glm::vec2(d.colliderHalfExtents)+glm::vec2(.041f))>.0001f)++failed;
        }
        auto at=d.currentColliderWorld[3];
        if(at.x<225 || at.x>460)++failed;
        d.target01=1;
    }
    for(int j=0;j<180;j++)sc->updateInteractiveDoors(1.f/60);
    for(auto& d:sc->interactiveDoors()) if((d.label.ends_with(" Del Playa")||d.label.ends_with(" El Nido")||d.label.ends_with(" Sabado Tarde")||d.label.ends_with(" El Embarcadero")||d.label.ends_with(" balcony")) && d.open01<.94f) ++failed;
    printf("AUDIT entries %d failures %d\n",count,failed);
    auto ray=[&](float x,float z){
        return phys->raycast(*sc,{x,.34f,z},{0,-1,0},1.6f,true,nullptr,0,false,false,false,true);
    };
    int entriesChecked=0;
    for(auto& d:sc->interactiveDoors())if((d.label.ends_with(" Del Playa")||d.label.ends_with(" El Nido")||d.label.ends_with(" Sabado Tarde")||d.label.ends_with(" El Embarcadero")||d.label.ends_with(" balcony"))){
        glm::vec3 axis=glm::normalize(glm::vec3(d.colliderLocalCenter.x,0,d.colliderLocalCenter.z));
        auto outDir=glm::vec3(axis.z,0,-axis.x);
        auto center=d.pivotWorld+axis*d.colliderHalfExtents.x;
        bool clear=true;
        for(float height:{.27f,1.f,1.67f})for(float side:{-.29f,.0f,.29f}){
            auto from=center+axis*side+glm::vec3(0,height,0)+.62f*outDir;
            auto h=phys->raycast(*sc,from,-outDir,1.26f,true);
            if(h.hit){
                printf("reject %s at %.2f %.2f %s\n",d.label.c_str(),side,height,h.doorIndex>=0?"door":sc->meshes()[reg.get<MeshRenderer>(h.entity).meshId].name.c_str());
                clear=false;
            }
        }
        for(float forward:{-.47f,-.13f,.33f,.84f}){
            auto p=center+outDir*forward; auto hit=phys->raycast(*sc,p+glm::vec3(0,.45f,0),{0,-1,0},1.6f,true,nullptr,0,false,false,false,true);
            if(!hit.hit || std::abs(center.y-hit.point.y)>.21f){
                printf("reject %s grade %.2f %.3f hit %d\n",d.label.c_str(),forward,hit.point.y,int(hit.hit));clear=false;
            }
        }
        for(float slope:{-.15f,0.f,.15f}){
            const auto foot=center+glm::vec3(0,.39f,0);
            const auto delta=outDir*.58f+axis*slope;
            for(float direction:{1.f,-1.f}){
                auto h=phys->sweepCamera(*sc,foot+direction*delta,foot-direction*delta,.30f,1.07f);
                if(h.hit){
                    printf("AUDIT sweep %s angle %.2f distance %.3f\n",d.label.c_str(),slope,h.distance);
                    if(h.entity!=INVALID_ENTITY && reg.has<MeshRenderer>(h.entity)){
                        auto mr=reg.get<MeshRenderer>(h.entity);
                        printf("AUDIT contact %s %s %.3f %.3f %.3f normal %.2f %.2f %.2f\n",sc->meshes()[mr.meshId].name.c_str(),sc->materials()[mr.materialId].name.c_str(),h.point.x,h.point.y,h.point.z,h.normal.x,h.normal.y,h.normal.z);
                    }
                    clear=false;
                }
            }
        }
        if(!clear){printf("AUDIT obstructed %s x%.2f z%.2f\n",d.label.c_str(),center.x,center.z);++failed;}
        ++entriesChecked;
    }
    printf("AUDIT probed entrances %d failures %d\n",entriesChecked,failed);
    auto roadHit=[&](auto h){
        if(!h.hit || !reg.has<MeshRenderer>(h.entity)) return false;
        auto& r=reg.get<MeshRenderer>(h.entity);
        const auto& name=sc->materials()[r.materialId].name;
        if(name=="6570 asphalt" || name=="Chip seal")return true;
        static int notes=0;
        if(notes++<10)printf("AUDIT unexpected road %.3f %.3f %.3f %s %s\n",h.point.x,h.point.y,h.point.z,name.c_str(),sc->meshes()[r.meshId].name.c_str());
        return false;
    };
    int traced=0;
    for(float offset:{-2.f,0.f,2.f}){
        for(float z:{12.f,-61.7f}){
            float last=-.48f;
            for(float x=218;x<=447;x+=.25f){
                auto hit=ray(x,z+offset);
                if(!roadHit(hit) || std::abs(hit.point.y-last)>.17f || std::abs(hit.point.y+.48f)>.18f){
                    if(failed<15)printf("AUDIT approach %.2f %.2f %.3f\n",x,z+offset,hit.point.y);
                    ++failed;
                }
                last=hit.point.y;++traced;
            }
        }
        for(float z=-61;z<=10;z+=.25f){
            auto hit=ray(447.8f+offset,z);
            if(!roadHit(hit) || std::abs(hit.point.y+.48f)>.18f)++failed;
            ++traced;
        }
    }
    printf("AUDIT inland probes %d failures %d\n",traced,failed);
    float maxStep=0;
    for(float lane:{-4.95f,-2.f,0.f,2.f,4.95f}){
        float prev=0;
        for(int k=0;k<744;++k){
            float x=256+k*.25f,z=60.73f+.178f*(x-263)+lane;
            auto h=ray(x,z);
            if(!h.hit || h.point.y<-.61f || h.point.y>-.22f){
                if(failed<5)printf("AUDIT road miss %.2f %.2f %.3f\n",x,z,h.point.y);
                ++failed;
            }
            if(k && std::abs(prev-h.point.y)>.10f)printf("AUDIT step at %.3f %.3f %.3f -> %.3f %s\n",x,z,prev,h.point.y,h.hit?sc->meshes()[reg.get<MeshRenderer>(h.entity).meshId].name.c_str():"-");
            if(k)maxStep=std::max(maxStep,std::abs(h.point.y-prev));
            prev=h.point.y;
        }
    }
    printf("AUDIT ground errors %d max step %.3f\n",failed,maxStep);
    int guards=0,panels=0,trees=0,ribs=0,roots=0,paved=0;
    auto dump=[&](Entity e,int kind){
        const auto& r=reg.get<MeshRenderer>(e);
        if(!r.visible)return;
        auto& m=sc->meshes()[r.meshId];
        auto& mat=sc->materials()[r.materialId];
        auto tr=reg.get<Transform>(e).matrix();
        if(!kind){
            if(m.name.starts_with("6570 / ") && glm::length(glm::vec3(tr[3]))>1.f){
                if(m.name.ends_with(" crown") && mat.name=="6570 canopy"){
                    ++trees;
                    if(m.indices.size()<600000)++failed;
                }
                if(m.name.ends_with(" sheath margins") && mat.name=="Palm 70 Leaf rib")++ribs;
                if(m.name.ends_with(" absorbing zone")){
                    ++roots;
                    auto p=glm::vec3(tr*glm::vec4((m.aabbMax+m.aabbMin)*.5f,1.f));
                    auto h=ray(p.x,p.z);
                    if(!h.hit || h.point.y<-.414f || h.point.y>-.301f){
                        printf("AUDIT root at %.3f %.3f ground %.4f hit %d\n",p.x,p.z,h.point.y,h.hit);
                        ++failed;
                    }
                }
            }
            if((m.name.starts_with("El Nido and Sabado") || m.name.starts_with("Del Playa east")) &&
                (mat.name=="6570 asphalt" || mat.name=="6570 broom" || mat.name=="6570 rolled")){
                const float reference=mat.name=="6570 asphalt"?1.f:mat.name=="6570 broom"?.962f:1.064f;
                for(size_t j=0;j+2<m.indices.size();j+=3){
                    auto& a=m.vertices[m.indices[j]];auto& b=m.vertices[m.indices[j+1]];
                    const float d=glm::distance(a.position,b.position);
                    if(d<.18f || std::abs(a.normal.y)<.99f)continue;
                    if(std::abs(std::hypot(a.u-b.u,a.v-b.v)/d-reference)>.018f)++failed;
                    ++paved;
                }
            }
            if(mat.name.starts_with("Cast ") && mat.name.size()==6){
                ++panels;if(mat.gpu.metallic>.01f || ((mat.gpu.gltfAuthored>>8)&255)!=1) ++failed;
            }
            if(m.name.find("D6563")==std::string::npos)return;
            kind=1;
        }
        for(size_t i=0;i+2<m.indices.size();i+=3){
            glm::vec3 v[3];
            for(int j=0;j<3;++j)v[j]=glm::vec3(tr*glm::vec4(m.positionAt(m.indices[i+j]),1));
            if(kind==1 && mat.name=="Sea glass.001"){
                ++guards;
                auto n=glm::normalize(glm::cross(v[1]-v[0],v[2]-v[0]));
                for(int j=0;j<3;++j) if(!(glm::dot(n,m.vertices[m.indices[i+j]].normal)>.999f))++failed;
            }
            out.write((const char*)&kind,4);out.write((const char*)v,36);
        }
    };
    for(auto e:reg.view<MeshRenderer>())dump(e,0);
    printf("AUDIT glazing %d cast %d tree parts %d failed %d\n",guards,panels,trees,failed);
    VehicleManager cars;
    cars.spawnIslaVistaVehicles(*sc,*phys);
    int k=1;
    for(auto& v:cars.vehicles()){
        ++k;
        for(auto* group:{&v.bodyGroup,&v.frontCrushGroup,&v.rearCrushGroup,&v.doorFLGroup,&v.doorFRGroup,&v.steerGroup,
                         &v.lightsHeadGroup,&v.lightsTailGroup,&v.glassWindshieldGroup,&v.glassRearGroup,&v.glassSideGroup,&v.leftPane,&v.rightPane})
            for(auto& part:group->entries)dump(part.entity,k);
        for(int j=0;j<4;++j){
            float low=100;glm::vec3 point{};
            for(auto& p:v.wheelGroup[j].entries){
                dump(p.entity,k);
                auto& m=sc->meshes()[reg.get<MeshRenderer>(p.entity).meshId];
                auto tr=reg.get<Transform>(p.entity).matrix();
                for(auto& vert:m.vertices){
                    auto w=glm::vec3(tr*glm::vec4(vert.position,1));
                    if(w.y<low){low=w.y;point=w;}
                }
            }
            auto h=ray(point.x,point.z);
            printf("AUDIT car %d wheel %d clearance %.4f\n",k,j,low-h.point.y);
            if(std::abs(low-h.point.y)>.009f)printf("AUDIT tire xz %.5f %.5f road %.5f setup %.5f\n",point.x,point.z,h.point.y,v.wheels[j].roadH);
            if(low==100 || !h.hit || std::abs(low-h.point.y)>.009f)++failed;
        }
    }
    // No access to the player's save. Run the real collision/debris code on
    // all four parked vehicles after checking the undamaged wheel positions.
    _putenv_s("CYBRVYBE_LIVE_CHECK","1");
    auto damage=std::make_unique<DestructionSystem>();
    damage->ensurePools(*sc);
    damage->beginLayout(*sc);
    int cut=0;
    for(const auto& v:cars.vehicles()){
        bool success=false;
        for(const auto* parts:{&v.glassWindshieldGroup,&v.glassRearGroup,&v.lightsHeadGroup}){
            if(success)break;
            for(auto& entry:parts->entries){
                auto& mr=reg.get<MeshRenderer>(entry.entity);
                auto& m=sc->meshes()[mr.meshId];
                if(!mr.visible || m.indices.size()<12)continue;
                glm::vec3 center=reg.get<Transform>(entry.entity).matrix()*glm::vec4(.5f*(m.aabbMin+m.aabbMax),1);
                if(!damage->fractureEntity(*sc,entry.entity,center,{0,.6f,2.f},{1.f,0,0},true))continue;
                if(mr.visible)++failed;
                ++cut;success=true;break;
            }
        }
        if(!success)++failed;
    }
    for(int frame=0;frame<12;++frame)damage->step(*sc,*phys,1.f/60);
    size_t live=0;
    for(auto e:sc->fragmentPool){
        const auto& m=sc->meshes()[reg.get<MeshRenderer>(e).meshId];
        if(!m.livePrefix)continue;
        ++live;
        if(!std::isfinite(glm::length(reg.get<Transform>(e).position)) ||
           m.livePrefix>m.vertices.size() || m.livePrefix%3)++failed;
        for(size_t i=m.livePrefix;i<m.vertices.size();++i)if(m.vertices[i].position!=glm::vec3(0))++failed;
    }
    printf("AUDIT vehicles fractured %d, active fragments %zu\n",cut,live);
    if(!live || cut!=4)++failed;
    printf("AUDIT failures %d done\n",failed);
    printf("AUDIT crowns %d ribs %d roots %d UV edges %d\n",trees,ribs,roots,paved);
    return trees!=71||trees!=ribs||trees!=roots||paved<1000||failed||count!=116||entriesChecked!=count||guards!=96||!panels||k!=5||maxStep>.165f;
}
