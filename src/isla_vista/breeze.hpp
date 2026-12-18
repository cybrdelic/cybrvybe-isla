#pragma once

// Isla Vista-specific foliage wind binder; core wind physics lives in scene/wind_breeze.hpp.
#include "scene/wind_breeze.hpp"
#include <map>

namespace aether::isla_vista {

using aether::wind::Breeze;
using aether::wind::Contact;
using aether::wind::Leaflets;
using aether::wind::brush;
using aether::wind::windSpeed;
using aether::wind::weatherEnabled;
using aether::wind::sampleWindVelocity;
using aether::wind::advance;
using aether::wind::flexPinnae;
using aether::wind::stepBreeze;
using aether::wind::partition;

inline bool coastalStudy(const Scene& s) {
    return std::string_view(s.environment().envMapPath).ends_with("isla-air-v1.hdr");
}

inline void bindBreeze(Scene& scene) {
    auto& reg = scene.registry();
    struct Pair { Entity rib = INVALID_ENTITY, leaf = INVALID_ENTITY; };
    std::map<std::string, Pair> crowns;
    std::vector<unsigned> uses(scene.meshes().size(), 0);
    size_t grass = 0, hedge = 0, fronds = 0;
    for (auto e : reg.view<MeshRenderer>()) {
        const auto& mr = reg.get<MeshRenderer>(e);
        if (!mr.visible) continue;
        const auto& m = scene.meshes()[mr.meshId];
        const std::string_view mat = scene.materials()[mr.materialId].name;
        const auto& tr = reg.get<Transform>(e);
        ++uses[mr.meshId];
        if ((mat == "Palm 70 Leaf rib" || mat == "6570 canopy") &&
            m.name.starts_with("6570 / ") && glm::length(tr.position) > 1.f) {
            const glm::vec3 base = m.name.starts_with("6570 / West specimen") ? glm::vec3(85.94f, 3.65f, 19.94f) :
                m.name.starts_with("6570 / Court left") ? glm::vec3(88.96f, 3.51f, 17.20f) :
                m.name.starts_with("6570 / Court right") ? glm::vec3(90.f, 3.62f, 17.f) : glm::vec3(82.36f, 2.53f, 18.78f);
            reg.emplace<Breeze>(e, Breeze{Breeze::Palm, glm::vec3(tr.matrix() * glm::vec4(base, 1)), {0, 1, 0}, 6.f, .00061f});
            continue;
        }
        if (mat.starts_with("Tiller ")) {
            reg.emplace<Breeze>(e, Breeze{Breeze::Grass, tr.position, {}, 18.f, .009f});
            ++grass;
        } else if (m.name.starts_with("6570 / Coprosma")) {
            reg.emplace<Breeze>(e, Breeze{Breeze::Hedge, {90.f, -.27f, 16.f}, {}, 8.f, .00145f});
            ++hedge;
        } else if (mat == "Palm 70 Leaf rib" && m.name.ends_with(" sheath margins"))
            crowns[m.name.substr(0, m.name.size() - 15)].rib = e;
        else if (mat == "6570 canopy" && m.name.ends_with(" crown"))
            crowns[m.name.substr(0, m.name.size() - 6)].leaf = e;
    }
    for (auto& [name, pair] : crowns) {
        if (pair.rib == INVALID_ENTITY || pair.leaf == INVALID_ENTITY) continue;
        const auto rib = reg.get<MeshRenderer>(pair.rib), leaf = reg.get<MeshRenderer>(pair.leaf);
        auto& meshes = scene.meshes();
        size_t size = meshes[rib.meshId].vertices.size();
        constexpr size_t stride = 55 * 11;
        const size_t n = size / stride;
        std::vector<MeshData> stalks, blades;
        if (!n || size % stride || meshes[leaf.meshId].vertices.size() % (n * 85) ||
            !partition(meshes[rib.meshId], n, stalks) || !partition(meshes[leaf.meshId], n, blades)) continue;
        const auto tf = reg.get<Transform>(pair.rib);
        const auto world = tf.matrix();
        if (world != reg.get<Transform>(pair.leaf).matrix()) continue;
        for (size_t i = 0; i < n; ++i) {
            const auto& v = stalks[i].vertices;
            const glm::vec3 pivot = glm::vec3(world * glm::vec4(v[3].position, 1.f));
            const auto arm = glm::mat3(world) * (v[stride - 8].position - v[3].position);
            const float span = std::max(.1f, glm::length(arm));
            const Breeze b{Breeze::Palm, pivot, glm::length(arm) > .01f ? arm : glm::vec3(0, 1, 0),
                           10.f / std::sqrt(span), .00032f * span * span};
            auto attach = [&](Entity e, MeshRenderer mr, MeshData& data, bool isBlade) {
                if (isBlade) { data.dynamic = true; data.deform.kind = 1; }
                if (i == 0 && uses[mr.meshId] > 1) {
                    const auto id = scene.addMesh(std::move(data));
                    reg.get<MeshRenderer>(e).meshId = id;
                } else if (i == 0) {
                    scene.meshes()[mr.meshId] = std::move(data);
                } else {
                    e = reg.create();
                    mr.meshId = scene.addMesh(std::move(data));
                    reg.emplace<Transform>(e, tf);
                    reg.emplace<PrevTransform>(e, PrevTransform{world});
                    reg.emplace<MeshRenderer>(e, mr);
                }
                reg.emplace<Breeze>(e, b);
                if (isBlade) reg.emplace<Leaflets>(e, Leaflets{{}, {}, world});
            };
            bool separated = true;
            for (size_t j = 0; j < blades[i].indices.size(); j += 3) {
                auto& index = blades[i].indices;
                separated &= index[j] / 85 == index[j + 1] / 85 && index[j] / 85 == index[j + 2] / 85;
            }
            attach(pair.rib, rib, stalks[i], false);
            attach(pair.leaf, leaf, blades[i], separated);
            ++fronds;
        }
    }
    AETHER_INFO("Coast", "Wind bound to %zu palm fronds, %zu grass instances, %zu hedge meshes", fronds, grass, hedge);
}

} // namespace aether::isla_vista
