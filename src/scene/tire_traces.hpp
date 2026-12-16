#pragma once
#include "core/types.hpp"
#include <array>
#include <algorithm>
#include <cmath>

namespace aether {
// Binding 17 after the fire emitter range. Header, spatial bounds, segments,
// then short-lived density kernels. No compute emitter or billboard geometry.
struct TireTraces {
    static constexpr unsigned batches=8, batchSize=16, capacity=batches*batchSize, clouds=64;
    static constexpr unsigned start=1+batches, vapor=start+capacity, words=vapor+clouds;
    std::array<ParticleEmitterGPU,words> gpu{};
    struct Contact { glm::vec3 last{}; float delay{}; bool valid{}; glm::vec3 lastEmission{};float lastTime=-10; };
    std::array<Contact,4> wheel{};
    unsigned cursor{}, puff{};
    float time{};
    void advance(float dt) {
        time+=dt;
        auto& header=gpu[0].params;
        header.x=time;
        if(time>header.z) header.y=0;
        if(time>header.w) gpu[0].extra.x=0;
    }
    void sample(unsigned i,glm::vec3 p,float watts,float width,float dt,bool grounded) {
        auto& w=wheel[i];
        w.delay=std::max(0.f,w.delay-dt);
        const float intensity=std::clamp((watts-1100.f)/11500.f,0.f,1.f);
        if(!grounded || intensity<=0) { w.valid=false; w.lastTime=-10; return; }
        auto& h=gpu[0];
        // Marking rubber requires much less slip work than producing visible smoke.
        const float vaporStrength=std::clamp((watts-8200.f)/29000.f,0.f,1.f);
        if(vaporStrength<=0.f) w.lastTime=-10.f;
        if(vaporStrength>0.f && w.delay<=0){
            auto& cloud=gpu[vapor+puff++%clouds];
            const float elapsed=time-w.lastTime;
            // Integrate emission over wheel travel instead of leaving gaps between samples.
            const auto span=elapsed>0 && elapsed<.18f && glm::distance(p,w.lastEmission)<8.f ?
                            p-w.lastEmission : glm::vec3(0);
            cloud.colorPower=glm::vec4(span,0);
            cloud.posRadius=glm::vec4(p-.5f*span+glm::vec3(0,.10f,0),time);
            w.lastEmission=p; w.lastTime=time;
            cloud.params={vaporStrength,1.f+.09f*float(puff%5),.12f*float(int(puff%7)-3),0};
            h.extra.x=float(std::min(puff,clouds));
            h.params.w=time+1.45f;
            w.delay=.10f;
        }
        const float d=glm::distance(w.last,p);
        if(!w.valid || d>1.5f){ w.last=p; w.valid=true; return; }
        if(d<.205f) return;
        const unsigned index=cursor++%capacity;
        auto& seg=gpu[start+index];
        seg.posRadius=glm::vec4(w.last,width);
        seg.colorPower=glm::vec4(p,intensity);
        seg.params.x=time;
        auto& bounds=gpu[1+index/batchSize];
        const auto lo=glm::min(w.last,p)-.24f, hi=glm::max(w.last,p)+.24f;
        if(index%batchSize==0){
            bounds.posRadius=glm::vec4(lo,0); bounds.colorPower=glm::vec4(hi,0);
            // On wrap, retain bounds for the old tail until it is overwritten.
            if(cursor>capacity) for(unsigned k=1;k<batchSize;++k){
                const auto& tail=gpu[start+index+k];
                bounds.posRadius=glm::min(bounds.posRadius,glm::min(tail.posRadius,tail.colorPower)-.24f);
                bounds.colorPower=glm::max(bounds.colorPower,glm::max(tail.posRadius,tail.colorPower)+.24f);
            }
        }
        bounds.posRadius=glm::min(bounds.posRadius,glm::vec4(lo,0));
        bounds.colorPower=glm::max(bounds.colorPower,glm::vec4(hi,0));
        w.last=p;
        h.params.y=float(std::min(cursor,capacity));
        h.params.z=time+32;
    }
};
}
