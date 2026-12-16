#pragma once

#include "ecs/ecs.hpp"
#include <cstring>

namespace aether {

// A transform may be edited directly and animation can write PrevTransform
// independently. Reuse a matrix only for bit-identical inputs, and restore it
// whenever the destination differs. No borrowed ECS pointers survive a frame.
class TransformSnapshot {
    std::vector<Transform> inputs;
    std::vector<PrevTransform> outputs;
public:
    void update(Registry& reg) {
        auto* current = reg.components<Transform>();
        auto* previous = reg.components<PrevTransform>();
        if (!previous || !current) return;
        const auto& src = current->data();
        auto& dst = previous->data();
        const auto& ids = current->entities();
        if (src.size() < 512 || ids != previous->entities()) {
            for (std::size_t i=0; i<src.size(); ++i) {
                if (previous->has(ids[i])) previous->get(ids[i]).matrix = src[i].matrix();
            }
            return;
        }
        // Dense street pools normally change only at the tail (the player).
        // Scan cache-sized groups using the platform's vectorized memcmp.
        const auto retained = inputs.size();
        inputs.resize(src.size());
        outputs.resize(src.size());
        constexpr std::size_t chunk = 64;
        for (std::size_t i=0; i<src.size(); i+=chunk) {
            const auto n = std::min(chunk,src.size()-i);
            if (i+n > retained || std::memcmp(src.data()+i,inputs.data()+i,n*sizeof(Transform))) {
                for (auto j=i; j<i+n; ++j) {
                    inputs[j] = src[j];
                    outputs[j].matrix = src[j].matrix();
                    dst[j] = outputs[j];
                }
            } else if (std::memcmp(outputs.data()+i,dst.data()+i,n*sizeof(PrevTransform))) {
                std::copy_n(outputs.data()+i,n,dst.data()+i);
            }
        }
    }
};

} // namespace aether
