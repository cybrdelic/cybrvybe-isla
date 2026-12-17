// Baked in world metres by scripts/bake_coast.py. Templates use local metres.
static bool installCoast(Scene& scene) {
    std::ifstream file(std::filesystem::path(AETHER_SHADER_DIR).parent_path() /
                       "assets/isla_vista/coast.ivc", std::ios::binary);
    auto read=[&](auto& value) {
        return bool(file.read(reinterpret_cast<char*>(&value),sizeof(value)));
    };
    char magic[4];
    u32 count;
    if(!read(magic)||memcmp(magic,"IVC2",4)||!read(count)||count>4096)return false;
    struct Chunk {
        char label[48]{}, material[16]{};
        std::array<float,3> rgb;
        u32 tag;
        std::vector<std::array<float,9>> faces;
        std::vector<std::array<float,5>> poses;
    };
    std::vector<Chunk> chunks(count);
    for(auto& c:chunks){
        u32 n,p;
        if(!read(c.label)||c.label[47]||!read(c.material)||c.material[15]||
           !read(c.rgb)||!read(c.tag)||!read(n)||!read(p)||(n==0)!=(std::string_view(c.material)=="botanical")||n>19000||!p||p>512)return false;
        if(std::string_view(c.label)=="grass.poses" && (c.tag>1u || p>500))return false;
        c.faces.resize(n);
        c.poses.resize(p);
        if(!file.read((char*)c.faces.data(),36ull*n)||!file.read((char*)c.poses.data(),20ull*p))return false;
        for(auto& f:c.faces)for(float a:f)if(!std::isfinite(a)||std::abs(a)>14000.f)return false;
        for(auto& t:c.poses)for(float a:t)if(!std::isfinite(a)||std::abs(a)>14000.f)return false;
    }
    auto& reg=scene.registry();
    // Keep a single renderer per source primitive, even after the east garden
    // and west grove have instantiated it. No mesh copies for planting.
    struct Stock {
        std::string_view prefix;
        glm::vec3 root{},extent{};
        std::map<u32,MeshRenderer> parts{};
    };
    Stock stock[]={
        {"T | Street crown 1"},{"T | Street crown 3"},{"T | Street crown 5"},
        {"6570 / West specimen "},{"6570 / Court left "},
        {"6570 / Court right "},{"6570 / Path specimen "},
        {"6570 / Border rosettes"},{"6570 / Coprosma border"},
        {"6570 | Sod tillers"},{"6570 | Sod tillers.001"},
        {"6570 | Sod tillers.002"},{"6570 | Sod tillers.003"}
    };
    for(auto e:reg.view<MeshRenderer>()){
        const auto& mr=reg.get<MeshRenderer>(e);
        if(mr.meshId>=scene.meshes().size())continue;
        const auto& name=scene.meshes()[mr.meshId].name;
        for(size_t n=0;n<std::size(stock);++n){
            auto& plant=stock[n];
            if(n>=9 ? name!=plant.prefix : !name.starts_with(plant.prefix))continue;
            auto visible=mr;
            visible.visible=visible.primaryVisible=visible.secondaryVisible=visible.castShadows=true;
            plant.parts.emplace(mr.meshId,visible);
        }
    }
    for(size_t n=3;n<std::size(stock);++n){
        auto& plant=stock[n];
        const bool palm=n<7;
        glm::vec3 lo(1e6f),hi(-1e6f);
        auto stem=[&](const MeshData& mesh){
            return std::string_view(mesh.name).substr(plant.prefix.size()).starts_with("stem");
        };
        for(const auto& [id,mr]:plant.parts){
            const auto& mesh=scene.meshes()[id];
            if(palm && !stem(mesh))continue;
            for(const auto& v:mesh.vertices){
                lo=glm::min(lo,v.position);
                hi=glm::max(hi,v.position);
            }
        }
        if(hi.x<=lo.x || hi.z<=lo.z)return false;
        plant.extent=hi-lo;
        plant.root={(lo.x+hi.x)*.5f,lo.y,(lo.z+hi.z)*.5f};
        if(palm){
            // Only sample the basal ring. Including the leaning shaft moves
            // the pivot off the ground contact, especially on Court right.
            glm::dvec2 sum(0);
            size_t countBase=0;
            for(const auto& [id,mr]:plant.parts){
                const auto& mesh=scene.meshes()[id];
                if(!stem(mesh))continue;
                for(const auto& v:mesh.vertices)if(v.position.y<=lo.y+.002f){
                    sum+=glm::dvec2(v.position.x,v.position.z);
                    ++countBase;
                }
            }
            if(!countBase)return false;
            plant.root={float(sum.x/countBase),lo.y,float(sum.y/countBase)};
        }
    }
    struct Finish { const char* source;float repeats; };
    const std::map<std::string,Finish> finishes={
        {"sward",{nullptr,.33f}},{"brick",{"Brick a",.46f}},
        {"stone",{"Travertine",.32f}},{"cast",{"Cast 0",.28f}},
        {"precast",{"Cast 0",.28f}},
        {"surf",{"6570 broom",.40f}},{"kerb",{"6570 rolled",.42f}},
        {"bitumen",{"6570 asphalt",.25f}},{"stripe",{"Line paint",.5f}},
        {"dg",{"Sand",.43f}},{"granite",{"Bedrock",.42f}},
        {"ochre",{"Siltstone",.34f}},{"clay",{"Tile roll",.48f}},
        {"cedar",{"Cedar",.48f}},{"tread",{"6570 cedar 2",.5f}},
        {"crib",{"Weathered",.44f}},{"oak",{"Oak",.46f}},
        {"zinc",{"Zinc",.38f}},{"bronze",{"Bronze drip",.38f}},
        {"iron",{"Iron",.45f}},{"pane",{"IV70 pane",.25f}},
        {"bark",{"Plane bark",.45f}},{"leaf",{"New leaf",.5f}},
        {"sage",{"Salt sage",.5f}},{"mulch",{"Leaf litter",.47f}},
        {"chaparral",{"Siltstone",.25f}},{"ridge",{"Bedrock",.25f}},
        {"water",{"Pacific water",.25f}}
    };
    std::unordered_map<std::string,u32> materials;
    // Validate before installing any chunks.
    for(const auto& c:chunks){
        const std::string surface=c.material;
        if(surface=="botanical" || materials.count(surface))continue;
        auto match=finishes.find(surface);
        if(match==finishes.end())return false;
        if(surface=="sward"){
            materials[surface]=makeFastMat(scene,"Coast sward",{.145f,.275f,.068f},.88f,0.f,42u);
            continue;
        }
        const auto id=findSceneMat(scene,match->second.source,~0u);
        if(id>=scene.materials().size()){
            AETHER_ERROR("Coast","Missing source material %s",match->second.source);
            return false;
        }
        auto entry=scene.materials()[id];
        entry.name="Coast "+surface;
        auto& gpu=entry.gpu;
        gpu.gltfAuthored=(gpu.gltfAuthored&0xffff00ffu)|((c.tag&255u)<<8u);
        gpu.gltfAlphaMode=1u;
        gpu.gltfAlphaFactor=1.f;
        gpu.transmission=0.f;
        if(surface=="pane" || surface=="water" || surface=="ridge" || surface=="chaparral")
            gpu.baseColor={c.rgb[0],c.rgb[1],c.rgb[2],1.f};
        if(surface=="pane"){gpu.roughness=.055f;gpu.metallic=.08f;}
        if(surface=="water"){gpu.roughness=.045f;gpu.metallic=0.f;gpu.ior=1.333f;}
        if(surface=="bronze" || surface=="zinc"){gpu.roughness=.31f;gpu.metallic=.76f;}
        materials[surface]=scene.addMaterial(std::move(entry));
    }
    // Accumulate unnormalized cross products across spatial chunk boundaries.
    using Point=std::array<float,3>;
    std::map<Point,glm::vec3> normals;
    auto smooth=[](const Chunk& c){
        std::string_view m=c.material;
        return m=="ridge" || m=="sward" || m=="leaf" || m=="sage";
    };
    for(const auto& c:chunks)if(smooth(c))for(const auto& f:c.faces){
        glm::vec3 a(f[0],f[1],f[2]),v(f[3],f[4],f[5]),w(f[6],f[7],f[8]);
        auto area=glm::cross(v-a,w-a);
        for(auto q:{a,v,w})
            normals.try_emplace(Point{q.x,q.y,q.z},glm::vec3(0)).first->second+=area;
    }
    const bool hasFeatheredGrass = std::filesystem::is_regular_file(
        std::filesystem::path(AETHER_SHADER_DIR).parent_path() / "assets/isla_props/micro_craft/flora_grass_clump_feathered.glb");
    size_t palm=0,grass=0;
    for(auto& c:chunks){
        const std::string surface=c.material;
        if(surface=="botanical"){
            const std::string_view kind=c.label;
            if(hasFeatheredGrass && kind=="grass.poses") continue;
            for(auto [x,y,z,yaw,s]:c.poses){
                size_t index=kind=="oak.poses" ? 0 : kind=="gum.poses" || kind=="pine.poses" ? 1 : 2;
                if(kind=="palm.poses"){
                    index=3+(palm++%4);
                    s=std::clamp(s,.95f,1.48f);
                }else if(kind=="rosette.poses")index=7;
                else if(kind=="hedge.poses")index=8;
                else if(kind=="grass.poses")index=9+(grass++%4);
                const auto& plant=stock[index];
                if(plant.parts.empty())continue;
                Transform t{};
                t.scale=glm::vec3(s);
                if(kind=="grass.poses"){
                    // Tag 1 stores yaw and the overlapped square side in metres.
                    // Older IVC2 files used depth and width without rotation.
                    float depth=s;
                    if(c.tag==0u){depth=yaw;yaw=0.f;}
                    t.scale={s/plant.extent.x,1.f,depth/plant.extent.z};
                    y-=.015f;
                }
                t.rotation=glm::angleAxis(yaw,glm::vec3(0,1,0));
                t.position=glm::vec3(x,y,z)-t.rotation*(t.scale*plant.root);
                for(const auto& [id,mr]:plant.parts){
                    auto e=reg.create();
                    reg.emplace<Transform>(e,t);
                    reg.emplace<PrevTransform>(e,PrevTransform{t.matrix()});
                    reg.emplace<MeshRenderer>(e,mr);
                }
            }
            continue;
        }
        const float repeats=finishes.at(surface).repeats;
        const auto mat=materials.at(surface);
        ArchBucket b;
        std::map<Point,u32> shared;
        for(auto& f:c.faces){
            glm::vec3 a(f[0],f[1],f[2]),v(f[3],f[4],f[5]),w(f[6],f[7],f[8]);
            if(smooth(c)){
                for(auto q:{a,v,w}){
                    Point key{q.x,q.y,q.z};
                    auto [it,fresh]=shared.try_emplace(key,u32(b.verts.size()));
                    if(fresh){
                        VertexGPU vert{};
                        vert.position=q;
                        auto n=normals.at(key);
                        vert.normal=glm::dot(n,n)>1e-20f ? glm::normalize(n) : glm::vec3(0,1,0);
                        vert.u=q.x*repeats;
                        vert.v=q.z*repeats;
                        vert.color=glm::vec4(1);
                        b.verts.push_back(vert);
                    }
                    b.indices.push_back(it->second);
                }
                continue;
            }
            auto n=glm::abs(glm::cross(v-a,w-a));
            auto uv=[&](glm::vec3 q){
                if(n.y>=std::max(n.x,n.z))return repeats*glm::vec2(q.x,q.z);
                return repeats*glm::vec2(n.x>n.z?q.z:q.x,q.y);
            };
            b.addTri(a,v,w,uv(a),uv(v),uv(w));
        }
        if(b.indices.empty())return false;
        MeshData mesh{};
        mesh.name="IVC/"+surface+"/"+c.label;
        mesh.vertices=std::move(b.verts);
        mesh.indices=std::move(b.indices);
        computeTangents(mesh);
        compactBatch(mesh);
        computeBounds(mesh);
        const auto id=scene.addMesh(std::move(mesh));
        for(auto [x,y,z,yaw,s]:c.poses){
            Transform t{};
            t.position={x,y,z};
            t.rotation=glm::angleAxis(yaw,glm::vec3(0,1,0));
            t.scale=glm::vec3(s);
            auto e=reg.create();
            reg.emplace<Transform>(e,t);
            reg.emplace<PrevTransform>(e,PrevTransform{t.matrix()});
            reg.emplace<MeshRenderer>(e,MeshRenderer{id,mat,true,true,true,true});
        }
    }
    return true;
}
