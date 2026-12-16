#include "../src/gameplay/vehicle_dynamics.hpp"
#include "../third_party/cybr-motion/src/traversal_clearance.hpp"
#include <cassert>
#include <cstdio>
#include <chrono>
using namespace aether::vehicle_dynamics;
struct Wheel {float y{}, roadH{}; bool grounded{};};
struct Car {float baseY{}, h{}, dh{}; Wheel wheels[4]{};};
struct Hit {bool hit; double dist; double nrm[3]{0,0,1};};

// Exhaust reference sums every cylinder independently. The old mixer
// evaluated cos for negative angles beyond the pulse and subtracted .55.
double reference(double phase, int kind, float load, bool legacy) {
    constexpr double cycle=12.566370614359172;
    constexpr double amps[]{1,.96,1.03,.97,1.02,.98,1,.95,1.04,.97};
    constexpr double jitter[]{0,.06,-.04,.05};
    double value=legacy?-.55:0.;
    const int count=kind?4:6;
    for(int i=0;i<count;++i){
        double d=phase-i*cycle/count-(kind==2?jitter[i]:0);
        double u=std::remainder(d+(legacy?cycle/2:0),cycle)/(kind?.72:.56);
        if((legacy?u:std::abs(u))>=cycle/8) continue;
        const double s=std::pow(std::cos(u),2);
        value+=amps[i+(kind?6:0)]*((1-load)*s+load*1.45*s*s);
    }
    return value;
}

int main() {
    double foot[]{0,0,0};
    for(double floor : {-.9, -.2, 0., .24}) {
        auto cast = [floor](auto o, auto, double range) {
            double gap = o[2] - (o[2] >= 2.1 ? 2.1 : floor);
            return Hit{gap >= 0 && gap <= range, gap};
        };
        assert(std::abs(cybr::motion::clearance::support(cast,foot,0,0)-floor)<1e-8);
    }
    auto miss = [](auto,auto,double){return Hit{false,0};};
    assert(cybr::motion::clearance::support(miss,foot,0,0)<-.42);
    for(int count=0;count<=4;++count) {
        Car v{};
        v.baseY=.3f; v.h=.05f; v.dh=-2;
        for(int i=0;i<4;++i) v.wheels[i]={.1f, i<count?.4f:-10.f, i<count};
        integrateHeight(v,.01f);
        assert(std::abs(v.baseY+v.h-.33f)<1e-6f);
        for(auto w:v.wheels) assert(std::abs(v.baseY+w.y-.4f)<1e-6f);
        if(count) assert(std::abs(v.baseY-.36f)<1e-6f);
    }
    constexpr double cycle = 4*3.141592653589793;
    for(int kind:{0,1,2}) for(float load:{0.f,.5f,1.f}) {
        double sum=0, mean=0, baseline=0;
        for(int i=1;i<=48000;++i) {
            mean+=reference(i*cycle/48000,kind,load,false)/48000;
            baseline+=reference(i*cycle/48000,kind,load,true)/48000;
        }
        int peaks=0;
        float prev=exhaust(0,kind,load);
        for(int i=1;i<=48000;++i) {
            float f=exhaust(i*cycle/48000,kind,load);
            assert(std::abs(f+mean-reference(i*cycle/48000,kind,load,false))<1e-6);
            peaks += prev<0 && f>=0;
            assert(std::abs(f-prev)<.002f);
            prev=f; sum+=f;
        }
        assert(std::abs(sum/48000)<1e-6 && peaks==(kind?4:6));
        printf("kind %d load %.1f old DC %.5f new %.9f\n",kind,load,baseline,sum/48000);
    }
    puts("PASS support, free fall, partial contact, pulse count, continuity and DC");
    for(int trial=0;trial<4;++trial) {
        const auto start=std::chrono::steady_clock::now();
        double sum=0;
        for(int n=0;n<480000;++n) sum+=exhaust((n%960)*cycle/960, n/160000, .5f);
        printf("480k samples %.3f ms checksum %.6f\n",std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-start).count(),sum);
    }
}
