// check_gi_work.py inserts the live GLSL snippets before compilation.
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <initializer_list>
using uint = unsigned;
/*FLAGS*/
struct vec4 {
    float x, y, z, w;
    explicit vec4(float v=0):x(v),y(v),z(v),w(v){}
    vec4(float a,float b,float c,float d):x(a),y(b),z(c),w(d){}
};
struct Cell {
    uint accum[3]{}, sampleCount{};
    int sh[3]{};
    uint keyTag{};
    vec4 resolvedRad, resolvedShDir;
};
static_assert(sizeof(Cell)==64);
struct { uint flags; } uSettings;
bool fullResolve;
void resolve(Cell* radCache, uint idx) {
    fullResolve = false;
    /*IDLE*/
    fullResolve = true;
}
bool loadTap(float weight,float minWeight,bool sparseGI,bool screenStabRecorder,bool isTransientLight) {
    vec4 cached(weight);
    return /*TAP*/;
}
bool stop(bool sparseGI,bool lastIndependentRay,uint diffuseCount,bool recordCacheSample,bool zero) {
    return /*STOP*/;
}
int main() {
    unsigned cases=0;
    for(bool dyn:{false,true}) for(uint idx:{0u,1u}) {
        const float decay=dyn ? .72f : .9985f;
        const float edge=.015f/decay;
        // Exact binary32 product via a 53-bit double intermediate.
        auto check=[&](uint tag,float w) {
            Cell storage[2];
            Cell& c=storage[idx];
            if(tag) {
                c.keyTag=tag;
                c.resolvedRad=vec4(4,5,6,w);
                c.resolvedShDir=vec4(-.5f,.25f,.125f,0);
            }
            Cell expected=c;
            float next=float(double(w)*double(decay));
            if(next<.015f) expected=Cell();
            else expected.resolvedRad.w=next;
            if(!idx) expected.resolvedShDir.w=1.f;
            uSettings.flags=RF_SPARSE_GI | (dyn?RF_DYNAMIC_LIGHTING:0);
            resolve(storage,idx);
            assert(!fullResolve && std::memcmp(&expected,&c,sizeof(c))==0);
            ++cases;
        };
        check(0,0); // empty immediately after clear
        for(float w:{0.f,std::nextafter(edge,0.f),edge,std::nextafter(edge,1.f),1.f})
            check(1u,w);
        for(uint i=0;i<=65536;++i) check(0xFFFFFFFFu,i/65536.f);
        Cell pair[2];
        pair[idx].sampleCount=1;
        resolve(pair,idx);
        assert(fullResolve);
        pair[idx].sampleCount=0;
        uSettings.flags=0;
        resolve(pair,idx);
        assert(fullResolve);
    }
    for(float lower:{.012f,.015f}) for(float w:{0.f,lower,std::nextafter(lower,1.f),
        std::nextafter(.045f,0.f),.045f,1.f}) for(bool rec:{false,true}) for(bool transient:{false,true}) {
        bool used=w>=.045f || ((transient || !rec) && w>lower);
        assert(loadTap(w,lower,true,rec,transient)==used);
        assert(loadTap(w,lower,false,rec,transient)==(w>lower));
    }
    for(int bits=0;bits<64;++bits) {
        bool enabled=bits&1, more=bits&2, reservoir=bits&4, deeper=bits&8, recording=bits&16, zero=bits&32;
        bool early=stop(enabled,!more && !reservoir,deeper,recording,zero);
        assert(early==(bits==33));
    }
    std::printf("PASS %u exact idle-cell checks, active and reference fallbacks, tap and termination predicates\n",cases);
}
