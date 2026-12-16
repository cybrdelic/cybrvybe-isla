#pragma once
#include "scene/mesh.hpp"
#include <map>
#include <utility>
#include <cmath>
#include <algorithm>

namespace aether::isla_vista {
// Split only static, opaque, widely scattered groups. Ownership is by the
// centroid, bounds are the union of full triangles, including seam vertices.
inline bool streetClusters(const MeshData& src, std::vector<MeshData>& parts) {
    if (!parts.empty()) return false;
    const auto span=src.aabbMax-src.aabbMin;
    const float maxXZ = std::max(span.x, span.z);
    const float minXZ = std::min(span.x, span.z);
    const bool wideStreet = (span.x>=160.f && span.z>=70.f) || (maxXZ>=160.f && minXZ>=40.f);
    if(src.dynamic || src.alphaTested || src.deform.kind || src.indices.size()>3*6000000 || src.indices.size()<3 ||
       src.indices.size()%3 || !wideStreet) return false;
    constexpr double cellWidth = 32.0;
    using Cell=std::pair<int,int>;
    std::map<Cell,std::vector<u32>> buckets;
    for(size_t f=0;f<src.indices.size();f+=3){
        glm::dvec3 sum(0.);
        for(size_t j=0;j<3;j++){
            const auto vi=src.indices[f+j];
            if(vi>=src.vertices.size()) return false;
            sum+=glm::dvec3(src.vertices[vi].position);
        }
        if(!(std::abs(sum.x)<1.e7 && std::abs(sum.z)<1.e7)) return false;
        auto& bucket=buckets[{int(std::floor(sum.x/(3.*cellWidth))),int(std::floor(sum.z/(3.*cellWidth)))}];
        bucket.insert(bucket.end(),src.indices.data()+f,src.indices.data()+f+3);
    }
    if(buckets.size()<2 || buckets.size()>128) return false;
    std::vector<u32> remap(src.vertices.size(),~0u);
    parts.reserve(buckets.size());
    for(const auto& [cell,indices]:buckets){
        auto& dst=parts.emplace_back();
        dst.name=src.name;
        dst.indices.reserve(indices.size());
        for(auto id:indices){
            auto& slot=remap[id];
            if(slot==~0u){
                slot=static_cast<u32>(dst.vertices.size());
                dst.vertices.push_back(src.vertices[id]);
            }
            dst.indices.push_back(slot);
        }
        for(auto id:indices) remap[id]=~0u;
        computeBounds(dst);
    }
    return true;
}
}
