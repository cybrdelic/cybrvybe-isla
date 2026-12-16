// Compare actual street import paths in fresh processes. No window or GPU.
#include "scene/gltf_loader.hpp"
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <memory>
using namespace aether;
int main(){
    auto scene=std::make_unique<Scene>();
    GltfImportOptions opts{};
    opts.authoredMaterialsOnly=true;
    opts.bypassCooked=std::getenv("CYBRVYBE_RAW")!=nullptr;
    auto t=std::chrono::steady_clock::now();
    if(!loadGltfScene("assets/isla_vista/block.gltf",*scene,glm::vec3(0),1.f,opts))return 1;
    double ms=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-t).count();
    unsigned long long sum=0;
    auto add=[&](const auto& vec){
        sum=(sum^vec.size())*1099511628211ULL;
        const auto* data=reinterpret_cast<const unsigned char*>(vec.data());
        for(size_t i=0;i<vec.size()*sizeof(*vec.data());++i) sum=(sum^data[i])*1099511628211ULL;
    };
    for(auto& m:scene->meshes()){add(m.vertices);add(m.indices);}
    for(auto& t:scene->textures())add(t.pixels);
    std::printf("CHECK %.2f ms, %zu meshes, %zu textures, payload %llx\n",ms,scene->meshes().size(),scene->textures().size(),sum);
}
