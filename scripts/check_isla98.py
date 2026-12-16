"""CPU-only checks of production helpers and GLSL. No Studio, devices, assets or performance runs."""
from pathlib import Path
import subprocess as sp
import sys, re, ast
root=Path(__file__).resolve().parents[1]
out=root/'out'/'isla98_checks'
out.mkdir(exist_ok=True,parents=True)
def read(name):
    return (root/name).read_text(encoding='utf-8')
def section(path,start,end):
    code=read(path)
    a=code.index(start)
    return code[a:code.index(end,a)]
ninja=read('build-fast/build.ninja')
cache=read('build-fast/CMakeCache.txt')
def dep(name):
    return re.search(r'^'+name+r'_SOURCE_DIR:\w+=(.*)$',cache,re.M)[1]
dev=r'call C:\VSBuildTools\Common7\Tools\VsDevCmd.bat -arch=x64 -host_arch=x64 >nul'
def run(cmd,name,wd=out):
    path=out/(name+'.log')
    with path.open('w') as log:
        proc=sp.run(cmd,shell=True,cwd=wd,stdout=log,stderr=sp.STDOUT)
    if proc.returncode:
        print(path,path.read_text(errors='replace')[-1250:])
        raise SystemExit(proc.returncode)
    print(name,'PASS',flush=True)
def compile_check(path):
    name=Path(path).name
    rule=ninja.split('\\'+name+'.obj: CXX_COMPILER',1)[1].split('\n\n')[0]
    flags=' '.join(l.split(' = ')[1] for l in rule.splitlines() if l.startswith(('  DEFINES','  INCLUDES')))
    run(f'{dev} && cl /nologo /EHsc /std:c++20 /Zs /utf-8 /DNDEBUG /MD /bigobj {flags} "{root/path}"',name,root/'build-fast')
def correctness():
    ast.parse(read('src/scene/isla_vista/build_vehicles_rt.py'))
    shader=section('src/gpu/shader_compiler.cpp','class ShaderIncluder','static std::atomic<int> g_glslangRefCount')
    contact=section('src/physics/physics.cpp','static bool boxContact','PhysicsRayHit PhysicsWorld::sweepCamera')
    triangle=section('src/physics/physics.cpp','static glm::vec3 closestPointOnTriangle','\n}\n')+'\n}\n'
    sweep=section('src/physics/physics.cpp','                float t=0;\n                for (int iter=0;iter<32','\n            }\n        }\n    }\n    // Live O(N) camera sweep')
    pair=section('src/gameplay/vehicle_sim.cpp','static void resolvePairs','void VehicleManager::syncVehicleTransforms')
    code=r'''
#include <filesystem>
#include <fstream>
#include <sstream>
#include <iostream>
#include <cassert>
#include <vector>
#include <array>
#include <glm/glm.hpp>
#include <glslang/Public/ShaderLang.h>
#include <glslang/Public/ResourceLimits.h>
#include "gameplay/street_game.hpp"
#include "gameplay/vehicle_dynamics.hpp"
namespace vehicle_dynamics=aether::vehicle_dynamics;
#include "traversal_clearance.hpp"
struct Scene { struct InteractiveDoor {
    glm::vec2 paneOpening{.45,1};
    glm::vec3 colliderHalfExtents{.50,1.065,.045};
    bool glassBroken=false;
}; };
using f32=float;
#include <map>
struct DrivableVehicle {
    bool poseDirty=false; double contactClock=0; std::map<std::size_t,double> pairUntil;
    float x=0,z=0,yaw=0,dyaw=0,baseY=0,h=0,vx=0,vz=0,damage01=0,alignmentError=0,frontCrush01=0,rearCrush01=0;
    struct { float mass=1000,width=2,length=4,height=1.6f,wheelbase=2.4f,track=1.6f; } profile;
};
struct WeaponAudioEngine {int sounds=0; void playCarCrash(float){++sounds;}};
''' + triangle+contact+pair+shader+r'''
struct Result {bool hit=false; int entity=-1, door=-1; float distance=1; glm::vec3 point{},normal{}; float depth=0;};
Result bodySweep(float bottom,float top,float axisHeight=1.f,float length=1.f){
    Result hit{};
    hit.distance=length;
    struct {int entity=1;} inst;
    glm::vec3 from(0,.542f,0),dir(1,0,0),to=from+length*dir;
    float radius=.3f;
    glm::vec3 x(.8f,bottom,-1),y(.8f,bottom,1),z(.8f,top,0);
''' + sweep + r'''
    return hit;
}
int main(){
    glm::vec3 n;float t;
    for(int axis=0;axis<3;axis++) for(float sign:{-1.f,1.f}){
        glm::vec3 d(0);d[axis]=sign;
        assert(boxContact({},d,glm::vec3(1),2,false,t,n) && t==1 && n==d);
        assert(boxContact(-d*3.f,d,glm::vec3(1),2,false,t,n) && t==2 && n==-d);
        assert(!boxContact({},d,glm::vec3(1),.99f,false,t,n));
        assert(boxContact(d*.75f,{},glm::vec3(1),0,true,t,n)&&t==0 && n==d);
    }
    auto rail=bodySweep(1.20f,1.26f);
    assert(rail.hit && std::abs(rail.distance-.5f)<.0001f);
    assert(!bodySweep(.0f,.24f).hit);
    assert(bodySweep(.0f,.26f).hit);
    assert(!bodySweep(1.95f,2.0f).hit);
    assert(!bodySweep(1.20f,1.26f,1.f,0.f).hit);
    Scene::InteractiveDoor door;
    bool pane;
    assert(leafContact(door,{0,0,-1},{0,0,1},door.colliderHalfExtents,2,false,t,n,pane) && pane);
    door.glassBroken=true;
    assert(!leafContact(door,{0,0,-1},{0,0,1},door.colliderHalfExtents,2,false,t,n,pane));
    assert(leafContact(door,{.48,0,-1},{0,0,1},door.colliderHalfExtents,2,false,t,n,pane) && !pane);
    WeaponAudioEngine audio;
    for(bool reverse:{false,true}){
        std::vector<DrivableVehicle> cars(2);
        auto& a=cars[reverse];auto& b=cars[!reverse];
        b.x=1.8f;b.profile.mass=2000;
        a.vx=b.vx=3;
        resolvePairs(cars,audio);
        assert(a.vx==3 && b.vx==3 && std::abs(b.x-a.x-1.92f)<1e-5);
        a.x=0;b.x=1.8f;a.vx=6;b.vx=-3;
        resolvePairs(cars,audio);
        assert(std::abs(a.vx+2*b.vx)<1e-5 && std::abs((b.vx-a.vx)-9.f*.21f/(1.f+.004f*81.f))<1e-5);
    }
    {
        std::vector<DrivableVehicle> pile(3);
        pile[2].x=40;
        WeaponAudioEngine sound;
        auto strike=[&](int partner){
            pile[0].x=0; pile[0].vx=6; pile[partner].x=1.8f;pile[partner].vx=-3;
            resolvePairs(pile,sound);
        };
        strike(1);
        const auto first=pile[0].damage01;
        strike(1);
        assert(sound.sounds==1 && pile[0].damage01==first && pile[0].vx<6);
        pile[1].x=40;strike(2);
        assert(sound.sounds==2 && pile[0].damage01>first);
        pile[0].contactClock=.26;
        strike(2);assert(sound.sounds==3);
    }
    std::vector<DrivableVehicle> offset(2);
    offset[0].vx=4;offset[1].x=1.8f;offset[1].z=.6f;
    resolvePairs(offset,audio);
    assert(offset[0].dyaw<0 && offset[1].dyaw<0);
    assert(std::abs(offset[0].vx+offset[1].vx-4)<1e-5);
    struct Support { bool hit; double dist; double nrm[3]; };
    const double foot[]{0,0,-2.5};
    auto ground=[](const double* p,const double*,double){return Support{true,p[2]+2.5,{0,0,1}};};
    auto miss=[](const double*,const double*,double){return Support{false,0,{0,0,0}};};
    assert(cybr::motion::clearance::support(ground,foot,-2.5,0)==-2.5);
    assert(cybr::motion::clearance::support(miss,foot,-2.5,0)<-2.92);
    aether::StreetGame game;
    game.slot=2;game.ammo[2]=0;game.tick(.01f,false,true);
    assert(game.reloadDuration>2 && game.reload>0 && game.reload<=game.reloadDuration);
    game.tick(3,false,false);game.tick(.01f,true,false);
    assert(game.queuedTap>0 && game.blockFire);
    game.observe(1,0,0,0,false,false,.01f);
    assert(game.queuedTap==0 && game.ammo[2]==5);
    glslang::InitializeProcess();
    for(int i=0;i<3;++i){
        const char* name=i?"gbuffer.rgen":"gbuffer.comp";
        const auto stage=i?EShLangRayGen:EShLangCompute;
        glslang::TShader s(stage);
        std::ifstream in(std::filesystem::path("../../../shaders")/name);
        std::ostringstream ss;ss<<in.rdbuf();auto text=ss.str();assert(!text.empty());
        const char* p=text.c_str();s.setStrings(&p,1);
        if(i==2)s.setPreamble("#define AETHER_USE_NV_SER 1\n");
        s.setEnvInput(glslang::EShSourceGlsl,stage,glslang::EShClientVulkan,130);
        s.setEnvClient(glslang::EShClientVulkan,glslang::EShTargetVulkan_1_3);
        s.setEnvTarget(glslang::EShTargetSpv,glslang::EShTargetSpv_1_6);
        ShaderIncluder inc("../../../shaders");
        auto flags=EShMessages(EShMsgSpvRules|EShMsgVulkanRules);
        if(!s.parse(GetDefaultResources(),460,false,flags,inc)){std::cerr<<s.getInfoLog();return 1;}
        glslang::TProgram program;program.addShader(&s);
        if(!program.link(flags)){std::cerr<<program.getInfoLog();return 1;}
    }
    glslang::FinalizeProcess();
}
'''
    (out/'cpu.cpp').write_text(code.replace('../../../shaders','../../shaders'),encoding='utf-8')
    libs=' '.join(f'"{p}"' for p in (root/'build-fast/_deps_local/glslang-build').rglob('*.lib'))
    inc=' '.join(f'/I"{p}"' for p in [dep('glm'),dep('glslang'),root/'src',root/'third_party/cybr-motion/include',root/'third_party/cybr-motion/src'])
    run(f'{dev} && cl /nologo /EHsc /std:c++20 /utf-8 /MD {inc} cpu.cpp {libs} && cpu.exe','cpu')
if __name__=='__main__':
    correctness()
    if '--syntax' in sys.argv:
        for d,files in [('src','app_entry'),('src/gameplay','character_controller controller vehicle_sim destruction check_walk'),('src/physics','physics active_ragdoll_bridge'),('src/scene','showcases scene isla_vista/world_upgrade'),('third_party/cybr-motion/src','session ipc_client native_backend physanim_v7')]:
            for f in files.split():
                compile_check(f'{d}/{f}.cpp')
