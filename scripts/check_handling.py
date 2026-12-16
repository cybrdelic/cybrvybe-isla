"""Flat-road handling comparison. Uses production dynamics without audio callbacks or live terrain seating."""
from check_isla98 import root, out, run, dev, ninja, read, sp
import re,math,struct,wave
from build_engine_bank import build
fixtures=out/'engine-test'
fixtures.mkdir(exist_ok=True)
for rpm in (900,3000,6000):
    for name,gain in [('coast',6000),('load',12000)]:
        n=int(48000*120/rpm)
        with wave.open(str(fixtures/f'{rpm}-{name}.wav'),'wb') as audio:
            audio.setparams((1,2,48000,0,'NONE',''))
            audio.writeframes(struct.pack(f'<{n}h',*(int(gain*math.sin(6*math.tau*i/n)) for i in range(n))))
build(fixtures,fixtures/'fixture.iva')
path='src/gameplay/vehicle_sim.cpp'
base=sp.check_output(['git','show','checkpoint/isla-driving-before:'+path],cwd=root).decode()
current=read(path)
def section(s,a,b):
    i=s.index(a)
    return s[i:s.index(b,i)]
def step(s,name):
    body=section(s[s.index('void VehicleManager::stepVehicleSubstep'):],'    const auto& p = v.profile;', '\n}\n')
    body=re.sub(r'if \(m_activeIdx >= 0 && &m_vehicles.*?\n            }','',body,flags=re.S)
    return 'void '+name+'(TestCar& v,const VehicleInput& in,float dt){\n'+body+'\n}\n'
code=r"""
#include <gameplay/vehicle_sim.hpp>
#include <gameplay/trial_store.hpp>
#include <sstream>
#include "gameplay/vehicle_dynamics.hpp"
#include <cstdio>
#include <cmath>
#include <cstdlib>
using namespace aether;
// Retain the checkpoint-only reverse latch in the comparison fixture.
struct TestCar : DrivableVehicle { bool reverseArmed=false; };
""" + section(current,'constexpr f32 kG','bool rayBoxIntersect')+section(current,'VehicleProfile makeSupraProfile()', '} // namespace')+step(base,'before')+step(current,'after')+r"""
struct Result { float peak, finalAngle, yaw, held; };
Result simulate(void (*step)(TestCar&,const VehicleInput&,float),VehicleProfile prof,float sign,float speed,int hold,handling::Mode mode,bool power=false){
    TestCar v{};
    v.profile=prof;
    v.engineRunning=true; v.range='D'; v.gear=1; v.vz=speed;
    v.rpm=3600; v.cgOffset=(prof.frontFraction-.5f)*prof.wheelbase;
    v.handlingState.mode=mode;
    int wheelPivotCnt[4]{};
    glm::vec3 wheelPivotAccum[4]{};
    float wheelRadMax[4]{};
    if(prof.id=="nova80_rt") for(int i=0;i<4;++i){
        wheelPivotCnt[i]=1;
        wheelPivotAccum[i]={(i%2?-1.f:1.f)*(i<2?.884f:.877f),.37f,i<2?1.43f:-1.43f};
        wheelRadMax[i]=.37f;
    }
""" + section(current,'    const f32 rearTurnRad','    // Seat imported wheels on the real street')+r"""
    for(auto& w:v.wheels){ w.grounded=true; w.omega=speed/w.radius; }
    float peak=0,beta=0;
    for(int i=0;i<960;i++){
        VehicleInput u{};
        u.steer=i<160?sign:(power && i<700?.72f*sign:0.f);
        u.handbrake=i>=96 && i<96+hold;
        u.throttle=i>165?(power && i<700?1.f:.36f):.15f;
        step(v,u,1.f/240);
        beta=std::atan2(v.vx,v.vz)*57.29578f;
        if(!std::isfinite(beta+v.dyaw+v.rpm+v.roll)) std::abort();
        peak=std::max(peak,std::abs(beta));
    }
    return {peak,std::abs(beta),v.dyaw,v.handlingState.bestTime};
}
int main(){
    int fail=0;
    for(float arm:{-2.f,-1.f,0.f,1.f,2.f}) for(float yaw:{-3.f,0.f,3.f})
    for(float speed:{-15.f,-2.f,0.f,3.f}) {
        const float r2=1.8f;
        const float j=vehicle_dynamics::wallImpulse(speed,yaw,arm,r2);
        const float next=speed+j, spin=yaw+arm*j/r2;
        if(next*next+spin*spin*r2>speed*speed+yaw*yaw*r2+.0002f) return 22;
        if(speed+arm*yaw>=0 && j!=0) return 23;
        if(speed+arm*yaw<-.05f && next+arm*spin<-.0001f) return 24;
    }
    engine_audio::Bank bank;
    bank.load(R"(TEST_PATH)");
    if(bank.ready || bank.mix(0,3000,0,.375f)!=.375f) return 25;
    bank.load(R"(BANK_PATH)");
    if(!bank.ready) return 26;
    for(int i=0;i<1000;++i){
        double phase=12.566370614359172*i/1000;
        const float expected=float(.24*.75*27000/32768*std::sin(3*phase));
        if(std::abs(bank.mix(phase,2500,.5f,0)-expected)>.0002f) return 27;
    }
    {
        TestCar car;
        car.profile=makeSupraProfile();
        car.range='D';car.engineRunning=true;car.manual=true;
        car.gear=1;car.vz=55;car.pendingShift=-1;
        for(auto& w:car.wheels){w.staticLoad=w.load=3500;w.inertia=1.5f;w.radius=w.effectiveRadius=.34f;}
        after(car,{},1.f/240);
        if(car.gear!=1 || car.pendingShift) return 28;
        car.pendingShift=1;
        after(car,{},1.f/240);
        if(car.gear!=2 || car.shiftTimer<=0) return 29;
    }
    handling::Trial trial;
    auto tick=[&](float x,bool button=false){trial.tick({x,0,0},0,.01f,button,true);};
    tick(0,true);tick(16);tick(32);tick(48,true);
    if(trial.phase!=handling::Trial::Ready || trial.count!=4) return 10;
    tick(0);tick(48);
    if(trial.next!=1 || trial.phase!=handling::Trial::Running) return 11;
    tick(16);tick(32);tick(48);
    if(trial.phase!=handling::Trial::Finish || std::abs(trial.best-.05f)>1e-6f) return 12;
    handling::Trial copy;
    auto testFile=std::filesystem::path(R"(TEST_PATH)");
    if(!handling::saveTrial(testFile,trial)) return 17;
    std::ifstream data(testFile);
    if(!handling::readTrial(data,copy) || copy.count!=4 || copy.best!=trial.best || copy.points[3].x!=48) return 18;
    for(const char* invalid:{"","IV1 129 0","IV1 3 12 0 0 0","IV1 3 -5","IV3 3 0"}) {
        std::istringstream broken(invalid);
        if(handling::readTrial(broken,copy) || copy.count!=4) return 19;
    }
    tick(48,true);tick(0);trial.tick({},0,.01f,false,false);
    if(trial.phase!=handling::Trial::Ready) return 13;
    handling::Trial foot;
    auto walk=[&](float x,float y,bool toggle=false){foot.tick({x,y,0},0,.01f,toggle,true,true);};
    walk(0,0,true);walk(6,0);walk(12,0);walk(18,0,true);walk(0,0);
    walk(6,3);
    if(foot.next!=1) return 20;
    walk(6,0);walk(12,0);walk(18,0);
    if(foot.phase!=handling::Trial::Finish) return 21;
    handling::State h;
    for(int i=0;i<24;++i) handling::update(h,1.f/240,0,18,0,0,.6f,1,true,true,true,true);
    if(std::abs(h.pressure-.5f)>1e-5f || std::abs(h.pedal-.6f)>1e-5f) return 14;
    if(handling::update(h,.01f,8,15,-2,0,.6f,0,false,true,false,true).steer!=0) return 15;
    for(float d:{-15.f,0.f,15.f}) {
        float transfer=handling::transfer(400,d,.29f,1.f,1.f/240);
        if(transfer*d<0 || std::abs(transfer)>116.001f) return 16;
    }
    for(auto p:{makeSupraProfile(),makeRav4Profile(),makeWillysProfile(),makeNovaProfile()}){
      for(auto mode:{handling::Mode::Street,handling::Mode::Sport,handling::Mode::Simulation}){
        if(p.kind==0 && mode!=handling::Mode::Simulation){
            auto run=simulate(after,p,1,18,72,mode,true);
            auto mirror=simulate(after,p,-1,18,72,mode,true);
            if(run.held<.9f || run.peak>45 || run.finalAngle>5 || std::abs(mirror.held-run.held)>.05f) ++fail;
            printf("Power held %.3fs peak %.2f end %.2f\n",run.held,run.peak,run.finalAngle);
        }
        float old=0,now=0,end=0,asym=0;
        for(float speed:{12.f,18.f,25.f})for(int hold:{0,48,96}){
          auto b=simulate(before,p,1,speed,hold,mode);
          auto l=simulate(after,p,1,speed,hold,mode);
          auto r=simulate(after,p,-1,speed,hold,mode);
          old=std::max(old,b.peak);now=std::max({now,l.peak,r.peak});
          end=std::max({end,l.finalAngle,r.finalAngle});
          asym=std::max(asym,std::abs(l.peak-r.peak));
        }
        printf("car %d mode %d peak %.2f -> %.2f final %.2f asym %.2f\n",int(p.kind),int(mode),old,now,end,asym);
        if(mode!=handling::Mode::Simulation && (now<10 || now>55 || end>5 || asym>3)) ++fail;
      }
    }
    return fail;
}
"""
(out/'drive.cpp').write_text(code.replace("BANK_PATH",str(fixtures/"fixture.iva")).replace("TEST_PATH",str(out/'trial-test.txt')),encoding='utf8')
rule=ninja.split('\\vehicle_sim.cpp.obj: CXX_COMPILER',1)[1].split('\n\n')[0]
flags=' '.join(l.split(' = ')[1] for l in rule.splitlines() if l.startswith(('  DEFINES','  INCLUDES')))
run(f'{dev} && cl /nologo /EHsc /std:c++20 /utf-8 /DNDEBUG /MD /bigobj /Gy {flags} "{out}/drive.cpp" /Fo"{out}/drive.obj" /Fe"{out}/drive.exe" /link /OPT:REF && "{out}/drive.exe"','drive',root/'build-fast')
print((out/'drive.log').read_text(errors='replace')[-800:])
