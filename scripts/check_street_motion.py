"""Offline motion and interaction checks. No Studio or graphics device."""
from check_isla98 import root,out,run,dev,dep,compile_check,read,section
import sys
code=r"""
#include <cassert>
#include <cmath>
#include <algorithm>
#include "stride_ground.hpp"
#include "gameplay/fracture.hpp"
#include "scene/door_clearance.hpp"
#include "gameplay/street_save.hpp"
#include "gameplay/courier.hpp"
#include <sstream>
#include "gameplay/foot_contact.hpp"
#include "gameplay/street_game.hpp"
#include <iostream>
// Execute the same triangle builder on a CPU-only mesh container.
using f32=float;
using u32=unsigned;
struct VertexGPU {glm::vec3 position,normal;glm::vec4 color;};
struct MeshData {std::string name;bool dynamic;std::vector<VertexGPU> vertices;std::vector<unsigned> indices;};
void computeTangents(MeshData&){}
void computeBounds(MeshData&){}
namespace fracture=aether::fracture;
#include "gameplay/mesh_break.hpp"
using namespace stride_ground;
using Game=aether::StreetGame;
int main(){
    const glm::vec3 half(.52f,1.1f,.035f);
    const glm::vec2 hole(.45f,1.f);
    assert(aether::leafDistance({},half,hole,false)==0);
    assert(aether::leafDistance({},half,hole,true)>.4f);
    assert(aether::leafDistance({.48f,0,0},half,hole,true)==0);
    assert(std::abs(aether::leafDistance({.15f,0,.435f},half,hole,true)-.5f)<1e-6);
    using namespace aether::street_save;
    Layout layout;
    layout["door/Side entry"]={true,true,true};
    layout["pane/Glass"]={false,false,true};
    const auto testFile=std::filesystem::current_path()/"layout-test.txt";
    assert(write(testFile,layout));
    Layout copy;
    std::ifstream data(testFile);
    assert(read(data,copy) && copy.size()==2 && copy.at("door/Side entry").reverse);
    for(auto bad:{"IVLayout1 -1", "IVLayout1 1 a 0 1", "IVLayout1 2 a 1 1 1 a 0 0 0",
                  "IVLayout1 0 garbage", "IVLayout2 1", "IVLayout1 1 a 0 0 2"}){
        std::istringstream in(bad);
        assert(!read(in,copy) && copy.size()==2 && copy.at("door/Side entry").broken);
    }
    aether::Courier job;
    job.toggle();
    auto advance=[&](float x,float z,bool inCar,float speed=0,float y=0) {
        return job.tick(.05f,x,y,z,inCar,inCar,0,speed,0,false);
    };
    advance(112,30,false,0,4);
    assert(job.phase==aether::Courier::Pickup);
    advance(112,30,false);
    advance(110,32,true);
    for(int i=0;i<25;++i) advance(81.5f,29.6f,true,4);
    assert(job.phase==aether::Courier::Transit);
    for(int i=0;i<16;++i) advance(81.5f,29.6f,true);
    assert(advance(81.5f,25.6f,false) && job.completed==1);
    assert(!advance(81.5f,25.6f,false));
    job.save(testFile.parent_path()/"courier-test.txt");
    aether::Courier other;
    std::ifstream scores(testFile.parent_path()/"courier-test.txt");
    assert(other.read(scores) && other.completed==1 && other.best==job.best);
    job.toggle();advance(112,30,false);advance(110,32,true);advance(110,32,false);
    assert(job.phase==aether::Courier::Failed);
    const auto cells=aether::fracture::pattern();
    double area=0;
    for(const auto& cell:cells){
        assert(cell.rim.size()>=3 && std::isfinite(cell.center.x+cell.center.y));
        for(size_t i=0;i<cell.rim.size();++i) {
            auto a=cell.rim[i],b=cell.rim[(i+1)%cell.rim.size()];
            assert(a.x>=0 && a.x<=1 && a.y>=0 && a.y<=1);
            area+=.5*(double(a.x)*b.y-double(a.y)*b.x);
            auto u=a-cell.center,v=b-cell.center;
            assert(u.x*v.y-u.y*v.x>1.e-7f);
        }
    }
    assert(std::abs(area-1.)<.00001);
    // Independent point coverage test away from the pane boundary.
    for(int i=0;i<101;++i) for(int j=0;j<103;++j) {
        glm::vec2 p((i+.315f)/101,(j+.215f)/103);
        int overlaps=0;
        for(const auto& cell:cells) {
            bool inside=true;
            for(size_t k=0;k<cell.rim.size();++k) {
                auto a=cell.rim[k]-p,b=cell.rim[(k+1)%cell.rim.size()]-p;
                if(a.x*b.y-a.y*b.x<0) {inside=false;break;}
            }
            overlaps+=inside;
        }
        assert(overlaps==1);
    }
    for(double dt:{1./30,1./50,1./120,1./240}){
        double vx=0,vy=0;
        for(auto goal:{3.5,-3.5,0.}){
            for(int i=0;i<int(1/dt);++i){
                double t=stride_ground::response(vx,vy,goal,0,dt,false);
                assert(t>=0 && t<=1);
                vx+=(goal-vx)*t;
            }
            assert(std::abs(vx-goal)<1e-6);
        }
    }
    const double f[]{1,0},l[]{0,1},stop[]{0,0},reverse[]{-2,0};
    auto side=direction(f,l,0,1,stop);
    auto back=direction(f,l,1,0,reverse);
    assert(side.x==0 && side.y==1 && back.x==-1 && back.y==0);
    assert(direction(f,l,0,0,stop).speed==0);
    for(int i=0;i<360;++i){
        double a=i*3.141592653589793/180, x=3*cos(a),y=3*sin(a);
        double fac=scale(x,y,1.45);
        assert(std::abs(std::hypot(x*fac,y*fac)-1.45)<1e-10);
    }
    assert(scale(.3,.4,1.45)==1);
    assert(footHeight(-5,.16,0)==.16 && footHeight(.7,0,0)==0);
    assert(footHeight(-5,-5,0)==0);
    assert(std::abs(collisionHeight(0)-1.76)<1e-8 && std::abs(collisionHeight(1)-1.24)<1e-8);
    for(int i=0;i<100;++i) assert(collisionHeight(.01*i)>=collisionHeight(.01*(i+1)));
    assert(lateJump(true,true,.08,-.8) && !lateJump(true,true,.10,-1));
    assert(!lateJump(true,false,.02,-.1) && !lateJump(true,true,.02,1));
    assert(landingJump(false,.04,.5,false) && !landingJump(false,0,.5,false));
    assert(!landingJump(true,.1,2,false) && !landingJump(true,.1,.3,true));
    aether::FootContact contacts;
    assert(contacts.tick(400,400,.01f,true,0,false)==-1);
    assert(contacts.tick(0,0,.01f,false,2,false)==-1);
    assert(contacts.tick(700,0,.01f,true,2,true)==0);
    assert(contacts.tick(700,0,.2f,true,2,false)==-1);
    assert(contacts.tick(10,690,.01f,true,2,false)==1);
    assert(contacts.tick(700,0,.01f,true,2,false)==-1);
    assert(contacts.tick(0,700,.2f,true,0,false)==-1);
    for(int count:{1,3,6,12,24,100}){
        float x=0,v=.42f;
        for(int j=0;j<count;++j) aether::settleLanding(x,v,.1f/count);
        assert(std::abs(x-.042*std::exp(-1.6))<1.e-6);
        assert(std::abs(v+.252*std::exp(-1.6))<1.e-6);
    }
    for(float dt:{1.f/30,1.f/60,1.f/144}){
        Game g;g.slot=2;g.ammo[2]=0;
        int starts=0,steps=0,ends=0;
        for(int i=0;i<500;++i){
            auto e=g.tick(dt,false,i==0);
            starts+=e.started;steps+=e.inserted;ends+=e.finished;
        }
        assert(starts==1 && ends==1 && steps==6 && g.ammo[2]==6);
        g.ammo[2]=1;g.tick(.36f,false,true);
        auto e=g.tick(dt,true,false);
        assert(!e.finished && !g.reload && g.ammo[2]==2 && !g.shellTimer);
        g.equip(1);g.ammo[1]=0;
        g.tick(dt,false,false);
        assert(g.tick(dt,true,false).empty);
        assert(!g.tick(dt,true,false).empty);
        g.tick(dt,false,true);
        assert(!g.tick(dt,false,false,false).finished && !g.reload && !g.ammo[1]);
        g.ammo[1]=3;
        g.tick(dt,false,true);
        assert(!g.tick(dt,false,false,true,true).finished && !g.reload);
        g.door=3;g.queuedTap=.1f;
        g.interrupt();
        assert(g.door==-1 && g.blockFire && !g.queuedTap);
    }
    std::cout<<"Motion bounds, contact selection and action events PASS\n";
}
"""
(out/'street_motion.cpp').write_text(code)
inc=' '.join(f'/I"{d}"' for d in [root/'src',root/'third_party/cybr-motion/src',root/'third_party/cybr-motion/include',dep('glm')])
run(f'{dev} && cl /nologo /EHsc /std:c++20 /utf-8 /MD {inc} street_motion.cpp && street_motion.exe','street_motion')
if '--syntax' in sys.argv:
    for name in ['src/scene/scene.cpp','src/gameplay/destruction.cpp','src/gameplay/controller.cpp','src/gameplay/character_controller.cpp','third_party/cybr-motion/src/physanim_v7.cpp','src/editor/ui.cpp','src/app_entry.cpp']:
        compile_check(name)
