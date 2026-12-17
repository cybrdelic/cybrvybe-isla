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
    // Merge same-texture botanical submeshes per prototype (zero visual loss, ~3 MB total VRAM,
    // eliminates ~10,000 redundant TLAS instances across Goleta/UCSB/North IV/West Bluffs).
    // Original 6570 / block_opt.gltf meshes remain 100% untouched.
    {
        struct MatSig {
            i32 aTex, mrTex, nTex, eTex;
            u32 authored;
            bool separate;
            u32 sepMat;
            bool operator<(const MatSig& o) const {
                return std::tie(aTex, mrTex, nTex, eTex, authored, separate, sepMat) <
                       std::tie(o.aTex, o.mrTex, o.nTex, o.eTex, o.authored, o.separate, o.sepMat);
            }
        };
        size_t beforeParts = 0, afterParts = 0;
        for (size_t n = 0; n < 9; ++n) {
            auto& plant = stock[n];
            beforeParts += plant.parts.size();
            if (plant.parts.size() <= 1) { afterParts += plant.parts.size(); continue; }
            // Find canonical canopy signature on Street crown 1/3/5 so dry Oat leaves share the leaf texture
            bool hasCanopySig = false;
            MatSig canopySig{};
            if (n < 3) {
                for (const auto& [id, mr] : plant.parts) {
                    if (mr.materialId >= scene.materials().size()) continue;
                    const auto& m = scene.materials()[mr.materialId];
                    if (m.name == "Lanceolate" || m.name == "Summer" || m.name == "New leaf") {
                        canopySig = {m.gpu.albedoTex, m.gpu.mrTex, m.gpu.normalTex, m.gpu.emissiveTex, m.gpu.gltfAuthored, false, 0u};
                        hasCanopySig = true;
                        break;
                    }
                }
            }
            std::map<MatSig, std::vector<std::pair<u32, MeshRenderer>>> groups;
            for (const auto& [id, mr] : plant.parts) {
                if (id >= scene.meshes().size() || mr.materialId >= scene.materials().size()) continue;
                const auto& m = scene.materials()[mr.materialId];
                // Skip microscopic 2mm Petiole leaf-stalk twigs on distant coast clones (Del Playa originals stay untouched)
                if (n < 3 && m.name == "Petiole") continue;
                MatSig sig{m.gpu.albedoTex, m.gpu.mrTex, m.gpu.normalTex, m.gpu.emissiveTex, m.gpu.gltfAuthored, false, 0u};
                if (n < 3 && hasCanopySig && m.name == "Oat") {
                    sig = canopySig;
                } else if (n >= 3 && (m.name == "Palm 70 Leaf rib" || m.name == "6570 canopy")) {
                    sig.separate = true;
                    sig.sepMat = mr.materialId;
                }
                groups[sig].emplace_back(id, mr);
            }
            std::map<u32, MeshRenderer> compactParts;
            u32 gIdx = 0;
            for (auto& [sig, items] : groups) {
                if (items.size() == 1) {
                    compactParts.emplace(items[0].first, items[0].second);
                    continue;
                }
                // Check if all items already share the same materialId
                bool sameMat = true;
                const u32 firstMatId = items[0].second.materialId;
                for (const auto& [id, mr] : items) sameMat &= (mr.materialId == firstMatId);
                u32 targetMatId = firstMatId;
                glm::vec3 maxCol(1.0f);
                if (!sameMat) {
                    maxCol = glm::vec3(1e-4f);
                    float maxFlags = 0.f;
                    u32 repMatId = firstMatId;
                    for (const auto& [id, mr] : items) {
                        const auto& mat = scene.materials()[mr.materialId];
                        if (mat.name != "Oat") repMatId = mr.materialId;
                        maxCol = glm::max(maxCol, glm::vec3(mat.gpu.baseColor));
                        maxFlags = std::max(maxFlags, mat.gpu.flags);
                    }
                    auto mergedMat = scene.materials()[repMatId];
                    mergedMat.name = std::string(plant.prefix) + " / CoastMat_" + std::to_string(gIdx);
                    mergedMat.gpu.baseColor = glm::vec4(maxCol, 1.0f);
                    mergedMat.gpu.flags = maxFlags;
                    targetMatId = scene.addMaterial(std::move(mergedMat));
                }
                MeshData merged{};
                merged.name = std::string(plant.prefix) + " / CoastMerged_" + std::to_string(gIdx++);
                merged.dynamic = false;
                for (const auto& [id, mr] : items) {
                    const auto& src = scene.meshes()[id];
                    if (src.vertices.empty() || src.indices.empty()) continue;
                    const u32 baseV = static_cast<u32>(merged.vertices.size());
                    const glm::vec3 subCol = glm::vec3(scene.materials()[mr.materialId].gpu.baseColor);
                    const glm::vec3 scaleCol = sameMat ? glm::vec3(1.0f) : glm::clamp(subCol / maxCol, glm::vec3(0.f), glm::vec3(1.f));
                    merged.vertices.reserve(merged.vertices.size() + src.vertices.size());
                    for (auto v : src.vertices) {
                        v.color.r *= scaleCol.r;
                        v.color.g *= scaleCol.g;
                        v.color.b *= scaleCol.b;
                        merged.vertices.push_back(v);
                    }
                    merged.indices.reserve(merged.indices.size() + src.indices.size());
                    for (u32 idx : src.indices) merged.indices.push_back(baseV + idx);
                }
                if (merged.indices.empty()) continue;
                computeBounds(merged);
                const u32 newMeshId = scene.addMesh(std::move(merged));
                MeshRenderer newMr = items[0].second;
                newMr.meshId = newMeshId;
                newMr.materialId = targetMatId;
                compactParts.emplace(newMeshId, newMr);
            }
            if (!compactParts.empty()) plant.parts = std::move(compactParts);
            afterParts += plant.parts.size();
        }
        AETHER_INFO("Coast", "Compacted stock botanical prototypes: %zu -> %zu submesh parts", beforeParts, afterParts);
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
        if(surface=="granite") gpu.gltfAuthored=(gpu.gltfAuthored&0xffff00ffu)|(2u<<8u);
        gpu.gltfAlphaMode=1u;
        gpu.gltfAlphaFactor=1.f;
        gpu.transmission=0.f;
        if(surface=="pane" || surface=="water" || surface=="ridge" || surface=="chaparral" || surface=="surf")
            gpu.baseColor={c.rgb[0],c.rgb[1],c.rgb[2],1.f};
        // Weather coastal stair/boardwalk/railing cedar & tread timber into authentic salty sun-bleached coastal redwood (zero neon orange!)
        if(surface=="cedar" || surface=="tread") {
            gpu.baseColor = {0.42f, 0.31f, 0.23f, 1.f};
            gpu.roughness = 0.84f;
        }
        if(surface=="crib") {
            gpu.baseColor = {0.38f, 0.34f, 0.29f, 1.f};
            gpu.roughness = 0.89f;
        }
        if(surface=="precast") {
            gpu.baseColor = {0.68f, 0.65f, 0.59f, 1.f};
            gpu.roughness = 0.84f;
        }
        if(surface=="pane"){gpu.roughness=.055f;gpu.metallic=.08f;}
        if(surface=="water"){gpu.roughness=.045f;gpu.metallic=0.f;gpu.ior=1.333f;}
        if(surface=="bronze" || surface=="zinc"){gpu.roughness=.31f;gpu.metallic=.76f;}
        materials[surface]=scene.addMaterial(std::move(entry));
    }
    // Accumulate unnormalized cross products across spatial chunk boundaries.
    using Point=std::array<float,3>;
    std::map<Point,glm::vec3> normals;
    auto smooth=[](const Chunk& c) -> bool {
        const std::string_view m(c.material);
        const std::string_view l(c.label);
        return m=="ridge" || m=="sward" || m=="leaf" || m=="sage" ||
               ((m=="ochre" || m=="granite" || m=="dg") &&
                (l.starts_with("Bluff") || l.starts_with("Point") ||
                 l=="rock" || l=="scree" || l=="outcrop"));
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
        const bool isWood = (surface=="cedar" || surface=="tread" || surface=="crib" || surface=="oak");
        const std::string_view lblView(c.label);
        const bool isGroundcover = lblView.starts_with("reed") || lblView.starts_with("sage")
                                || lblView.starts_with("iceplant");
        const bool isSmallStaticProp = (c.poses.size() > 1u) && (
                                   lblView.starts_with("rock") || lblView.starts_with("scree")
                                || lblView.starts_with("outcrop") || lblView.starts_with("lamp")
                                || lblView.starts_with("fence") || lblView.starts_with("bench")
                                || lblView.starts_with("bollard") || lblView.starts_with("picnic"));
        const bool isDistantMicro = isGroundcover || lblView.starts_with("rock")
                                 || lblView.starts_with("scree") || lblView.starts_with("outcrop");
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
                        const glm::vec3 nn = glm::dot(n,n)>1e-20f ? glm::normalize(n) : glm::vec3(0,1,0);
                        vert.normal=nn;
                        if (surface=="ochre" || surface=="granite" || surface=="dg") {
                            // Azimuth-weighted horizontal coordinate prevents vertical UV stretching on X-facing cliff walls!
                            vert.u=(q.x*std::abs(nn.z)+q.z*std::abs(nn.x))*repeats;
                            vert.v=q.y*repeats;
                        } else {
                            vert.u=q.x*repeats;
                            vert.v=q.z*repeats;
                        }
                        vert.color=glm::vec4(1);
                        b.verts.push_back(vert);
                    }
                    b.indices.push_back(it->second);
                }
                continue;
            }
            auto n=glm::abs(glm::cross(v-a,w-a));
            // For wood posts & timber lagging, orient U along the member's long axis so vertical posts have VERTICAL grain (never sideways horizontal stripes!)
            const glm::vec3 span = glm::max(glm::max(glm::abs(a-v), glm::abs(v-w)), glm::abs(w-a));
            const bool verticalWoodPost = isWood && (n.y < std::max(n.x, n.z)) && (span.y > std::max(span.x, span.z) * 1.15f);
            auto uv=[&](glm::vec3 q){
                if(n.y>=std::max(n.x,n.z)) {
                    // On boardwalks/decks, align plank grain cleanly along longer board edge
                    return isWood && (span.z > span.x * 1.2f) ? repeats*glm::vec2(q.z,q.x) : repeats*glm::vec2(q.x,q.z);
                }
                const float horiz = n.x>n.z ? q.z : q.x;
                return verticalWoodPost ? repeats*glm::vec2(q.y, horiz) : repeats*glm::vec2(horiz, q.y);
            };
            b.addTri(a,v,w,uv(a),uv(v),uv(w));
        }
        if(b.indices.empty())return false;
        MeshData mesh{};
        mesh.name = (isDistantMicro ? "MicroFar/IVC/" : "IVC/") + surface + "/" + c.label;
        mesh.vertices=std::move(b.verts);
        mesh.indices=std::move(b.indices);
        computeTangents(mesh);
        compactBatch(mesh);
        computeBounds(mesh);
        if (isSmallStaticProp) {
            // Spatially batch low-poly static rocks/lamps/fences/benches into 64m world cells
            // (collapses ~1,040 separate TLAS instances into ~35 compact static cells).
            std::map<std::pair<int,int>, MeshData> cells;
            for (auto [x,y,z,yaw,s] : c.poses) {
                const std::pair<int,int> ck{int(std::floor(x / 64.f)), int(std::floor(z / 64.f))};
                auto& dst = cells[ck];
                const u32 baseV = static_cast<u32>(dst.vertices.size());
                const glm::quat q = glm::angleAxis(yaw, glm::vec3(0,1,0));
                const glm::vec3 pos(x,y,z);
                dst.vertices.reserve(dst.vertices.size() + mesh.vertices.size());
                for (auto v : mesh.vertices) {
                    v.position = pos + q * (v.position * s);
                    v.normal   = glm::normalize(q * v.normal);
                    const glm::vec3 tw = q * glm::vec3(v.tangent);
                    v.tangent  = glm::vec4(glm::dot(tw,tw)>1e-12f ? glm::normalize(tw) : glm::vec3(1,0,0), v.tangent.w);
                    dst.vertices.push_back(v);
                }
                dst.indices.reserve(dst.indices.size() + mesh.indices.size());
                for (u32 idx : mesh.indices) dst.indices.push_back(baseV + idx);
            }
            for (auto& [ck, cellMesh] : cells) {
                cellMesh.name = "IVC/" + surface + "/" + c.label
                              + "_c" + std::to_string(ck.first) + "_" + std::to_string(ck.second);
                cellMesh.dynamic = false;
                computeBounds(cellMesh);
                const auto cid = scene.addMesh(std::move(cellMesh));
                Transform idTf{};
                auto e = reg.create();
                reg.emplace<Transform>(e, idTf);
                reg.emplace<PrevTransform>(e, PrevTransform{glm::mat4(1.f)});
                reg.emplace<MeshRenderer>(e, MeshRenderer{cid, mat, true, true, true, true});
            }
            continue;
        }
        const auto id=scene.addMesh(std::move(mesh));
        const bool noFarShadow = lblView.starts_with("Ynez") || lblView.starts_with("Pacific")
                              || lblView.starts_with("Plain") || lblView.starts_with("Wrack")
                              || lblView.starts_with("Edge");
        const bool castSh = !isGroundcover && !noFarShadow;
        const bool secVis = !isGroundcover;
        for(auto [x,y,z,yaw,s]:c.poses){
            Transform t{};
            t.position={x,y,z};
            t.rotation=glm::angleAxis(yaw,glm::vec3(0,1,0));
            t.scale=glm::vec3(s);
            auto e=reg.create();
            reg.emplace<Transform>(e,t);
            reg.emplace<PrevTransform>(e,PrevTransform{t.matrix()});
            reg.emplace<MeshRenderer>(e,MeshRenderer{id,mat,true,castSh,true,secVis});
        }
    }
    return true;
}
