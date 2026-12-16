// Analytic ray oracles for stacked storeys, fall-through, lips and jump clearance.
#include "../third_party/cybr-motion/src/traversal_clearance.hpp"
#include <cassert>
#include <cstdio>
using namespace cybr::motion::clearance;
struct Hit { bool hit=false; double dist=0, nrm[3]={0,0,1}; };
int main() {
    const double start[]{0.,0.,0.}, lip[]{.7,0.,.38}, into[]{1.,0.};
    auto climb=[&](double roof,double width,bool barrier) {
        auto ray=[&](const double* o,const double* d,double distance) {
            double t=100.;
            if (d[2]>0 && o[2]<roof) t=roof-o[2];
            if (d[2]<0 && o[0]>.7 && std::abs(o[1])<width) t=o[2]-1.4;
            if (barrier && d[0]>0 && o[0]<1.) t=(1.-o[0])/d[0];
            return Hit{t>=0 && t<=distance,t};
        };
        return route(ray,start,lip,into,1.4,1.42,0.,1.4);
    };
    assert(climb(5.,1.,false));
    assert(!climb(2.6,1.,false));
    assert(!climb(5.,.15,false));
    assert(!climb(5.,1.,true));
    auto roof=[](auto o,auto,double len){ double t=1.82-o[2]; return Hit{t<=len,t}; };
    assert(std::abs(ascend(roof,start,.08)-.03)<1.e-6);
    const double fallen[]{0.,0.,-.55};
    auto crack=[](auto o,auto,double len){return Hit{std::abs(o[0])>.04 && o[2]<=len,o[2]};};
    auto floor=[](auto o,auto,double len){return Hit{o[2]<=len,o[2]};};
    auto gap=[](auto,auto,double){return Hit{};};
    assert(std::abs(support(floor,fallen,.22,-4.))<1.e-6);
    assert(std::abs(support(crack,start,0.,-4.))<1.e-6);
    assert(support(gap,start,0.,-4.)<-.42);
    std::puts("PASS open ledge, ceiling, unsupported edge, barrier, jump, thin floor, crack and gap");
}
