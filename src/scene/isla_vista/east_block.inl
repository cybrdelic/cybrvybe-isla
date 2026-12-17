// The legacy survey ended with a rounded curb crossing Del Playa. Cut
// affected surfaces against the same station as the first new cross section.
void cutDistrictSurface(MeshData& m,float start,float low,float high){
    if(m.aabbMax.x<=start || m.aabbMax.z<=low || m.aabbMin.z>=high)return;
    // Rectangle subtraction on the triangulated terrain. Preserve the original
    // interpolated surface everywhere outside the new right of way.
    std::vector<u32> ix;
    auto emit=[&](const auto& poly){
        for(size_t j=2;j<poly.size();++j)ix.insert(ix.end(),{poly[0],poly[j-1],poly[j]});
    };
    for(size_t i=0;i+2<m.indices.size();i+=3){
        std::vector<u32> poly(m.indices.begin()+i,m.indices.begin()+i+3);
        for(auto plane:std::array<glm::vec3,3>{{{0,start,1},{2,low,1},{2,high,-1}}}){
            if(poly.empty())break;
            bool entirelyOutside=true,entirelyInside=true;
            for(auto j:poly){
                float d=(m.vertices[j].position[int(plane.x)]-plane.y)*plane.z;
                entirelyOutside &= d<=0; entirelyInside &= d>=0;
            }
            if(entirelyOutside){emit(poly);break;}
            if(entirelyInside)continue;
            std::vector<u32> inside,outside;
            int ax=int(plane.x);
            float sign=plane.z;
            for(size_t j=0;j<poly.size();++j){
                auto a=m.vertices[poly[j]],b=m.vertices[poly[(j+1)%poly.size()]];
                float u=(a.position[ax]-plane.y)*sign,v=(b.position[ax]-plane.y)*sign;
                if(u<=0)outside.push_back(poly[j]);
                if(u>=0)inside.push_back(poly[j]);
                if(u*v<0){
                    float t=u/(u-v);
                    a.position=glm::mix(a.position,b.position,t);a.position[ax]=plane.y;
                    a.u=glm::mix(a.u,b.u,t);a.v=glm::mix(a.v,b.v,t);
                    a.color=glm::mix(a.color,b.color,t);
                    auto n=glm::mix(a.normal,b.normal,t);
                    if(glm::dot(n,n)>1.e-12f)a.normal=glm::normalize(n);
                    auto tangent=glm::mix(glm::vec3(a.tangent),glm::vec3(b.tangent),t);
                    tangent-=a.normal*glm::dot(tangent,a.normal);
                    if(glm::dot(tangent,tangent)>1.e-12f)
                        a.tangent=glm::vec4(glm::normalize(tangent),t<.5f?a.tangent.w:b.tangent.w);
                    inside.push_back(u32(m.vertices.size()));outside.push_back(u32(m.vertices.size()));
                    m.vertices.push_back(a);
                }
            }
            emit(outside);poly.swap(inside);
        }
    }
    m.indices.swap(ix);
    if(!m.indices.empty()){
        m.aabbMin=m.aabbMax=m.vertices[m.indices.front()].position;
        for(auto id:m.indices){
            m.aabbMin=glm::min(m.aabbMin,m.vertices[id].position);
            m.aabbMax=glm::max(m.aabbMax,m.vertices[id].position);
        }
    }
    m.gpuDirty=true;
}
void trimRoadEnd(MeshData& m){
    if(!m.name.starts_with("G |"))return;
    cutDistrictSurface(m,257,47,82);
    cutDistrictSurface(m,217.5f,-67.72f,-56.82f);
    cutDistrictSurface(m,222.35f,6.45f,17.65f);
}
bool installEastBlock(Scene& scene){
    auto path=std::filesystem::path(AETHER_SHADER_DIR).parent_path()/"assets/isla_vista/del_playa_east.ivm";
    std::ifstream in(path,std::ios::binary);
    char magic[4];u32 count=0;
    if(!in.read(magic,4)||std::memcmp(magic,"IVE4",4)||!in.read((char*)&count,4)||count>2048||!count)return false;
    std::unordered_map<std::string,u32> ids;
    for(u32 i=0;i<scene.materials().size();++i)ids.emplace(scene.materials()[i].name,i);
    std::vector<std::pair<std::string,ArchBatch>> groups;
    size_t total=0;
    for(u32 i=0;i<count;++i){
        char key[49]{},name[49]{};u32 num=0;
        if(!in.read(key,48)||!in.read(name,48)||!in.read((char*)&num,4)||num>300000||total+num>1920000)return false;
        if(!ids.count(name)){AETHER_ERROR("East","Unresolved surface %s",name);return false;}
        const std::string_view surface(name);
        const bool slab=surface=="6570 broom" || surface=="Concrete";
        const bool curb=surface=="Drain pan" || surface=="6570 rolled";
        const bool road=surface=="6570 asphalt" || surface=="Chip seal";
        total+=num;
        std::vector<std::array<float,9>> vertices(num);
        if(!in.read((char*)vertices.data(),num*36ull))return false;
        const std::string prefix=surface=="Dune grass"?"G | Formation.East":key;
        std::map<std::pair<int,int>,size_t> cells;
        for(auto& v:vertices){
            for(auto x:v) if(!std::isfinite(x)||std::abs(x)>1000)return false;
            glm::vec3 a(v[0],v[1],v[2]),b(v[3],v[4],v[5]),c(v[6],v[7],v[8]);
            const auto mid=(a+b+c)/3.f;
            auto& slot=cells[{int(std::floor(mid.x/32)),int(std::floor(mid.z/32))}];
            if(!slot || groups[slot-1].second.mat(ids.at(name)).indices.size()>=3*19000){
                groups.emplace_back(prefix+".IVC."+std::to_string(groups.size()),ArchBatch{});
                slot=groups.size();
            }
            auto& bucket=groups[slot-1].second.mat(ids.at(name));
            auto n=glm::abs(glm::cross(b-a,c-a));
            // Orthonormal metre charts on sloping and vertical surfaces.
            // Keep the measured pavement phase on flat running surfaces.
            const auto normal=glm::normalize(glm::cross(b-a,c-a));
            const bool top=n.y>=std::max(n.x,n.z);
            const auto seed=(!top && n.x>=n.z)?glm::vec3(0,0,1):glm::vec3(1,0,0);
            const auto U=glm::normalize(seed-normal*glm::dot(seed,normal));
            auto V=glm::cross(normal,U);
            if((top?V.z:V.y)<0)V=-V;
            auto uv=[&](glm::vec3 p){
                // Measured G | Running surface, Tooled panels and Kerb charts.
                if(road)return glm::vec2(p.x+.68f,p.z-1.21f);
                if(slab || curb){
                    if(top && normal.y*normal.y>.9999f)
                        return curb ? glm::vec2(1.04688f*p.x+.18934f*p.z-84.84523f,
                                                 .18949f*p.x-1.04689f*p.z+8.93810f)
                                    : glm::vec2(.94617f*p.x+.17110f*p.z-76.67197f,
                                                 .17123f*p.x-.94618f*p.z+8.22425f);
                    return glm::vec2(glm::dot(p,U),-glm::dot(p,V))*(curb?1.064f:.962f);
                }
                return glm::vec2(glm::dot(p,U),glm::dot(p,V))*.5f;
            };
            const auto uvA=uv(a),ab=uv(b)-uvA,ac=uv(c)-uvA;
            const auto begin=bucket.verts.size();
            bucket.addTri(a,b,c,uvA,uvA+ab,uvA+ac);
            const float det=ab.x*ac.y-ab.y*ac.x;
            if(std::abs(det)>1.e-11f){
                const auto t=glm::normalize(((b-a)*ac.y-(c-a)*ab.y)/det);
                for(auto j=begin;j<bucket.verts.size();++j)
                    bucket.verts[j].tangent=glm::vec4(t,det<0?-1.f:1.f);
            }
        }
    }
    struct Entry {char number[12];float x,y,z,dx,dz;};
    struct Tree {float x,z,h;};
    static_assert(sizeof(Entry)==32 && sizeof(Tree)==12);
    u32 buildings=0,trees=0;
    if(!in.read((char*)&buildings,4)||!in.read((char*)&trees,4)||(buildings<55||buildings>160)||trees>512)return false;
    std::vector<Entry> entries(buildings);std::vector<Tree> garden(trees);
    if(!in.read((char*)entries.data(),buildings*sizeof(Entry)) ||
       !in.read((char*)garden.data(),trees*sizeof(Tree)))return false;
    u32 lampCount=0;
    if(!in.read((char*)&lampCount,4)||lampCount>640)return false;
    std::vector<std::array<float,3>> lamps(lampCount);
    if(!in.read((char*)lamps.data(),lampCount*12)||in.peek()!=std::char_traits<char>::eof())return false;
    for(auto [x,y,z]:lamps)if(!(x>230 && x<460 && z>-70 && z<160 && y>1 && y<9))return false;
    for(auto& e:entries) if(e.number[11] || !(std::abs(std::hypot(e.dx,e.dz)-1)<.001f) ||
        !(e.x>225 && e.x<460 && e.z>-70 && e.z<160 && e.y>-.6f && e.y<6.f))return false;
    for(auto& t:garden)if(!(t.x>240 && t.x<456 && t.z>-70 && t.z<160 && t.h>.5f && t.h<2))return false;
    for(auto [x,y,z]:lamps){
        DynamicLightGPU dl{};
        dl.posRadius={x,y,z,.082f};
        dl.colorIntensity={1.f,.88f,.7f,38000.f};
        dl.dirSpot={0,-1,0,-2};
        dl.spotParams={-2,7.f,0,0};
        scene.roomLights.push_back(dl);
    }
    for(auto& m:scene.meshes())trimRoadEnd(m);
    size_t savedVertices=0;
    for(auto& [key,group]:groups){
        const auto begin=scene.meshes().size();
        group.flushStatic(scene,key);
        for(size_t i=begin;i<scene.meshes().size();++i)savedVertices+=compactBatch(scene.meshes()[i]);
    }
    AETHER_INFO("District","Shared %zu identical vertex records across triangle corners",savedVertices);
    for(auto& e:entries){
        Scene::InteractiveDoor door{};
        const std::string code(e.number,2);
        const bool sliding=e.number[6]=='S';
        door.label=std::string(e.number+2,4)+(code=="EN"?" El Nido":code=="ST"?" Sabado Tarde":
                                              code=="EE"?" El Embarcadero":" Del Playa");
        door.pivotWorld={e.x,e.y,e.z};door.maxOpenAngleRad=-1.56f;
        door.colliderLocalCenter={e.dx*.52f,1.12f,e.dz*.52f};
        door.colliderHalfExtents={.52f,1.12f,.029f};
        door.colliderYaw=std::atan2(-e.dz,e.dx);
        door.interactAnchorLocal={e.dx*.94f,1.04f,e.dz*.94f};
        auto point=[&](float x,float y,float d){return glm::vec3(x*e.dx+d*e.dz,y,x*e.dz-d*e.dx);};
        ArchBatch leaf;
        if(sliding){
            // IVE4 extension: address, S and a four-digit sash width in millimetres.
            int mm=0;
            for(int i=7;i<11;++i){
                if(e.number[i]<'0'||e.number[i]>'9')return false;
                mm=10*mm+(e.number[i]-'0');
            }
            if(mm<650||mm>1550)return false;
            const float span=mm*.001f,h=2.272f;
            door.kind=Scene::DoorKind::Sliding;
            door.maxOpenAngleRad=0;
            door.slideDeltaWorld=point(span-.021f,0,0);
            door.colliderLocalCenter=point(.5f*span,.5f*h,0);
            door.colliderHalfExtents={.5f*span,.5f*h,.018f};
            door.interactAnchorLocal=point(.06f,1.04f,0);
            auto& frame=leaf.mat(ids.at("Anodized white"));
            auto rim=[&](float a,float d){
                return std::array<glm::vec3,4>{point(a,a,d),point(span-a,a,d),
                    point(span-a,h-a,d),point(a,h-a,d)};
            };
            auto last=rim(.041f,-.006f);
            for(auto p:std::array<glm::vec2,8>{{{.044f,-.014f},{.041f,-.018f},
                {.004f,-.018f},{0,-.014f},{0,.014f},{.004f,.018f},{.041f,.018f},{.041f,-.006f}}}){
                auto next=rim(p.x,p.y);
                for(int i=0;i<4;++i)frame.addQuad(last[i],last[(i+1)%4],next[(i+1)%4],next[i]);
                last=next;
            }
            auto glass=rim(.041f,0);
            leaf.mat(ids.at("IV2_ClearGlass")).addQuad(glass[0],glass[1],glass[2],glass[3]);
            auto& pull=leaf.mat(ids.at("IV2_DarkBronze"));
            auto grip=[&](int i,int j){
                float a=kPi*i/16,b=kPi*j/5;
                return point(.023f+.008f*std::sin(b),1.04f+(.107f+.008f*std::cos(b))*std::cos(a),
                    .014f+(.048f+.008f*std::cos(b))*std::sin(a));
            };
            for(int i=0;i<16;++i)for(int j=0;j<10;++j)
                pull.addQuad(grip(i,j),grip(i+1,j),grip(i+1,j+1),grip(i,j+1));
            door.label+=" balcony";
            leaf.flushToPropGroup(scene,"East slider "+door.label,door.prop);
            // Share the visible inner rim with collision, fracture and layout restore.
            for (u32 i=0;i<door.prop.entries.size();++i) {
                const auto entity=door.prop.entries[i].entity;
                if (entity!=INVALID_ENTITY && scene.registry().has<MeshRenderer>(entity) &&
                    scene.registry().get<MeshRenderer>(entity).materialId==ids.at("IV2_ClearGlass")) {
                    door.glassSubEntryIdx=i;
                    door.paneOpening=glm::vec2(span,h)*.5f-glm::vec2(.041f);
                    break;
                }
            }
            scene.addInteractiveDoor(std::move(door));
            continue;
        }
        auto finish=door.label=="6501 El Nido"?"Redwood door":door.label=="6511 Sabado Tarde"?"Blue door":"Oak";
        auto& timber=leaf.mat(ids.at(ids.count(finish)?finish:"Oak"));
        // Continuous bevel, rails, recessed field and raised central panel.
        auto ring=[&](float gap,float d){
            return std::array<glm::vec3,4>{point(gap,gap,d),point(gap,2.24f-gap,d),
                point(1.04f-gap,2.24f-gap,d),point(1.04f-gap,gap,d)};
        };
        auto prev=ring(.162f,-.014f);
        timber.addQuad(prev[3],prev[2],prev[1],prev[0]);
        for(glm::vec2 profile:std::array<glm::vec2,10>{{{.143f,-.008f},{.121f,-.022f},{.006f,-.022f},{0,-.016f},
            {0,.016f},{.006f,.022f},{.121f,.022f},{.137f,.028f},{.152f,.009f},{.162f,.014f}}}){
            auto next=ring(profile.x,profile.y);
            for(int i=0;i<4;++i)timber.addQuad(prev[i],prev[(i+1)%4],next[(i+1)%4],next[i]);
            prev=next;
        }
        timber.addQuad(prev[0],prev[1],prev[2],prev[3]);
        auto& hardware=leaf.mat(ids.at("Brass"));
        for(float sign:{-1.f,1.f}){
            auto arc=[&](int i,int j){
                float a=kPi*i/24.f,b=kPi*j/6.f;
                float r=.037f+.011f*std::cos(b);
                return point(.955f-r*(1-std::cos(a))-.008f*i,1.04f+.011f*std::sin(b),sign*(.02f+r*std::sin(a)));
            };
            for(int i=0;i<24;++i)for(int j=0;j<12;++j)
                hardware.addQuad(arc(i,j),arc(i+1,j),arc(i+1,j+1),arc(i,j+1));
        }
        leaf.flushToPropGroup(scene,"East entry "+door.label,door.prop);
        scene.addInteractiveDoor(std::move(door));
    }
    // Reuse complete authored botanical assets, preserving root-to-crown transforms.
    auto& registry=scene.registry();
    // The old tree layer extended east of the modelled lots. Relocate whole
    // crowns together, including every stem and petiole sharing their origin.
    // Coordinates refer to open verges outside the new walls and service cuts.
    constexpr float moves[][4]={
#include "east_trees.inl"
    };
    for(auto e:registry.view<MeshRenderer>()){
        auto& mr=registry.get<MeshRenderer>(e);
        if(!scene.meshes()[mr.meshId].name.starts_with("T | Street crown") || !registry.has<Transform>(e)) continue;
        auto& tf=registry.get<Transform>(e);
        for(auto& p:moves)if(std::hypot(tf.position.x-p[0],tf.position.z-p[1])<.08f){
            tf.position={p[2],-.375f,p[3]};
            if(registry.has<PrevTransform>(e))registry.get<PrevTransform>(e).matrix=tf.matrix();
            break;
        }
    }
    // Copy the full set of bark, stems and foliage from one source instance
    // per crown. Never accumulate the materials of repeated street instances.
    struct Crown {glm::vec3 origin{};std::vector<MeshRenderer> parts;};
    Crown crowns[4];
    for(auto entity:registry.view<MeshRenderer>()){
        auto mr=registry.get<MeshRenderer>(entity);
        if(!mr.visible||!registry.has<Transform>(entity))continue;
        const auto& label=scene.meshes()[mr.meshId].name;
        constexpr std::string_view prefix="T | Street crown ";
        if(!label.starts_with(prefix)||label.size()<=prefix.size())continue;
        int i=label[prefix.size()]-'0';
        if(i<0||i>=4)continue;
        auto pos=registry.get<Transform>(entity).position;
        if(crowns[i].parts.empty())crowns[i].origin=pos;
        if(glm::distance(pos,crowns[i].origin)<.001f)crowns[i].parts.push_back(mr);
    }
    constexpr float habitat[][4]={
        {409.72f,-.387f,3.47f,.83f},{451.18f,-.39f,22.24f,.64f},
        {441.29f,-.39f,21.51f,.66f},{379.24f,-.4f,4.29f,.43f},
#include "east_canopy.inl"
    };
    for(size_t j=0;j<std::size(habitat);++j){
        const auto& p=habitat[j];
        Transform t{};
        t.position={p[0],p[1],p[2]};
        t.scale={.74f*p[3],p[3],.74f*p[3]};
        t.rotation=glm::angleAxis(float(j)*2.4f,glm::vec3(0,1,0));
        for(auto part:crowns[j%4].parts){
            auto e=registry.create();
            registry.emplace<Transform>(e,t);registry.emplace<PrevTransform>(e,PrevTransform{t.matrix()});
            registry.emplace<MeshRenderer>(e,part);
        }
    }
    // Absolute stem bases measured from block.gltf. Share each full specimen.
    struct Specimen {
        const char* prefix;glm::vec3 root;float height;
        std::vector<MeshRenderer> parts;
    };
    Specimen stock[]={
        {"6570 / West specimen ",{85.941f,-.31193f,19.940f},6.50f,{}},
        {"6570 / Court left ",{89.101f,-.29818f,17.214f},5.37f,{}},
        {"6570 / Court right ",{89.481f,-.31402f,17.007f},5.27f,{}},
        {"6570 / Path specimen ",{82.356f,-.32363f,18.787f},4.60f,{}}
    };
    for(auto e:registry.view<MeshRenderer>()){
        const auto mr=registry.get<MeshRenderer>(e);
        if(!mr.visible)continue;
        const auto& label=scene.meshes()[mr.meshId].name;
        for(auto& plant:stock)if(label.starts_with(plant.prefix))plant.parts.push_back(mr);
    }
    unsigned planted=0;
    for(auto& tree:garden){
        if(tree.z>68.f+.13f*tree.x)continue;
        auto& plant=stock[(unsigned(tree.x*71)+unsigned((tree.z+100)*83))%4];
        if(plant.parts.empty())continue;
        const float aspect=std::clamp(8.f*tree.h/plant.height,.86f,1.55f);
        Transform tf{};
        tf.rotation=glm::angleAxis(std::fmod(tree.x*1.37f,6.2831853f),glm::vec3(0,1,0));
        const float width=std::min(aspect,plant.height>6.f?.90f:1.16f);
        tf.scale={width,aspect,width};
        tf.position=glm::vec3(tree.x,-.405f,tree.z)-tf.rotation*(tf.scale*plant.root);
        for(auto mr:plant.parts){
            auto e=registry.create();
            registry.emplace<Transform>(e,tf);registry.emplace<PrevTransform>(e,PrevTransform{tf.matrix()});
            registry.emplace<MeshRenderer>(e,mr);
        }
        ++planted;
    }
    AETHER_INFO("District","Planted %u full specimens, part counts %zu %zu %zu %zu",planted,
                stock[0].parts.size(),stock[1].parts.size(),stock[2].parts.size(),stock[3].parts.size());
    scene.eastInstalled=true;
    AETHER_INFO("District","Del Playa east loaded %u groups and %zu triangles",count,total);
    return true;
}
