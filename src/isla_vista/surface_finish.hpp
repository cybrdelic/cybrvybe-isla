#pragma once
#include "scene/mesh.hpp"
#include <algorithm>
#include <array>
#include <unordered_set>
#include <unordered_map>
#include <cstring>
#include <cmath>

namespace aether::isla_vista {
// Only cyclic permutations of the same vertex indices are equivalent.
// Separate charts, reversed winding and independently authored fans survive.
struct FaceKey {
    std::array<u32,3> v;
    bool operator==(const FaceKey&) const = default;
    struct Hash {
        size_t operator()(const FaceKey& k) const {
            return (size_t(k.v[0])*16777619u+k.v[1])*16777619u+k.v[2];
        }
    };
};
// Compact a finished batch only after tangent generation. Use exact attribute
// bytes so a UV cut, reversed face or split normal is never merged by proximity.
inline size_t compactBatch(MeshData& mesh){
    if(mesh.vertices.empty() || mesh.indices.empty())return 0;
    std::unordered_map<std::string_view,u32> index;
    index.reserve(mesh.vertices.size());
    std::vector<VertexGPU> vertices;
    vertices.reserve(mesh.vertices.size());
    for(auto& id:mesh.indices){
        const auto& v=mesh.vertices[id];
        const std::string_view key(reinterpret_cast<const char*>(&v),sizeof(v));
        auto [it,inserted]=index.try_emplace(key,u32(vertices.size()));
        if(inserted) vertices.push_back(v);
        id=it->second;
    }
    const auto saved=mesh.vertices.size()-vertices.size();
    index.clear();
    mesh.vertices.swap(vertices);
    if(saved)mesh.vertices.shrink_to_fit();
    return saved;
}
inline size_t finishSurface(MeshData& m,bool flatGlazing,bool dedup=true){
    std::unordered_set<FaceKey,FaceKey::Hash> seen;
    if(dedup)seen.reserve(m.indices.size()/3);
    size_t write=0;
    for(size_t i=0;i+2<m.indices.size();i+=3){
        auto a=m.indices[i],b=m.indices[i+1],c=m.indices[i+2];
        if(std::max({a,b,c})>=m.vertices.size())continue;
        auto p=m.vertices[a].position;
        auto n=glm::cross(m.vertices[b].position-p,m.vertices[c].position-p);
        if(!(glm::dot(n,n)>1.e-22f))continue;
        FaceKey key=(a<b && a<c)?FaceKey{{a,b,c}}:b<c?FaceKey{{b,c,a}}:FaceKey{{c,a,b}};
        if(dedup && !seen.insert(key).second) continue;
        m.indices[write++]=a;m.indices[write++]=b;m.indices[write++]=c;
    }
    const size_t removed=(m.indices.size()-write)/3;
    m.indices.resize(write);
    if(flatGlazing && write){
        // The measured 6563 guard has smooth imported edge normals even at
        // right-angle glass returns. Split only those faces, preserving both skins.
        std::vector<VertexGPU> corners;
        corners.reserve(write);
        for(size_t i=0;i<write;i+=3){
            auto p=m.vertices[m.indices[i]].position;
            auto n=glm::normalize(glm::cross(m.vertices[m.indices[i+1]].position-p,m.vertices[m.indices[i+2]].position-p));
            for(int j=0;j<3;++j){
                auto v=m.vertices[m.indices[i+j]];
                v.normal=n;
                m.indices[i+j]=u32(corners.size());
                corners.push_back(v);
            }
        }
        m.vertices.swap(corners);computeTangents(m);compactBatch(m);
    }
    if(removed || flatGlazing)m.gpuDirty=true;
    return removed;
}
}
