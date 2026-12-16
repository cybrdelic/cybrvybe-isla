"""CPU-only regression probe. Extract the production step without the sound callback."""
from check_isla98 import out,root,read,dev,ninja,run
import re,json,struct
def section(s,a,b):
    i=s.index(a)
    return s[i:s.index(b,i)]
src=read('src/gameplay/vehicle_sim.cpp')
step=section(src[src.index('void VehicleManager::stepVehicleSubstep'):],'    const auto& p = v.profile;', '\n}\n')
step=re.sub(r'if \(m_activeIdx >= 0 && &m_vehicles.*?\n            }','',step,flags=re.S)
file=out/'panels.bin'
with file.open('wb') as fp:
    for glb in (root/'assets/isla_vista/vehicles').glob('*_rt.glb'):
        data=glb.read_bytes()
        end=20+struct.unpack_from('<I',data,12)[0]
        doc=json.loads(data[20:end])
        def values(index,n):
            ac=doc['accessors'][index]
            view=doc['bufferViews'][ac['bufferView']]
            pos=end+8+view.get('byteOffset',0)+ac.get('byteOffset',0)
            fmt='<'+str(n)+{5123:'H',5125:'I',5126:'f',5121:'B'}[ac['componentType']]
            for k in range(ac['count']):
                yield struct.unpack_from(fmt,data,pos+k*view.get('byteStride',struct.calcsize(fmt)))
        for m in doc['meshes']:
            if not (m.get('name','').startswith(('Glass_','Lights_')) or m.get('name','').endswith(('__57_lens','__10_glass','__79_XA30 smoke'))): continue
            for p in m['primitives']:
                xyz=list(values(p['attributes']['POSITION'],3))
                indices=list(values(p['indices'],1))
                fp.write(struct.pack('<80sII',(glb.stem+'/'+m['name']).encode(),len(xyz),len(indices)))
                for v in xyz: fp.write(struct.pack('<fff',*v))
                for (i,) in indices: fp.write(struct.pack('<I',i))
code=r"""
#include "gameplay/vehicle_sim.hpp"
#include "gameplay/vehicle_dynamics.hpp"
#include "gameplay/structural.hpp"
#include <cstdio>
#include <cstdlib>
using namespace aether;
""" + section(src,'constexpr f32 kG','bool rayBoxIntersect')+section(src,'VehicleProfile makeSupraProfile()', '} // namespace')+r"""
void integrate(DrivableVehicle& v,const VehicleInput& in,float dt){
""" +step+r"""
}
int main(){
    int errors=0;
    mesh_break::Soup wall;
    for(auto p:{glm::vec3(-1,-1,0),glm::vec3(1,-1,0),glm::vec3(1,1,0),
                glm::vec3(1,1,0),glm::vec3(-1,1,0),glm::vec3(-1,-1,0)}){
        VertexGPU x{};x.position=p;x.normal={0,0,1};wall.push_back(x);
    }
    auto area=[](auto& f){
        double sum=0;
        for(size_t i=0;i<f.size();i+=3)
            sum+=.5*std::abs(glm::cross(f[i+1].position-f[i].position,f[i+2].position-f[i].position).z);
        return sum;
    };
    for(unsigned i=0;i<8;++i){
        auto mat=structure::Substance(i);
        auto layer=structure::properties(mat);
        structure::Cut c{{.025f,.015f,0},{0,0,1},layer.radius,layer.depth,mat};
        auto r=structure::cutSurface(wall,c);
        if(!r.changed || area(r.removed)<.001 || !r.unsupported.empty()) return 11;
        double expected=4+(i==6?area(r.removed):0);
        if(std::abs(area(r.remainder)+area(r.removed)-expected)>1e-5) return 12;
        c.point.x=2;
        if(structure::cutSurface(wall,c).changed) return 13;
    }
    structure::Cut seam{{0,0,0},{0,0,1},1.2f,.1f,structure::Substance::masonry};
    auto unsupported=structure::cutSurface(wall,seam);
    if(unsupported.unsupported.empty() || unsupported.remainder.empty()) return 14;
    printf("PASS 8 material profiles, area conservation, miss and detached upper span\n");
    for(auto prof:{makeSupraProfile(),makeRav4Profile(),makeWillysProfile()}) for(float speed:{0.f,12.f}){
        DrivableVehicle v{};
        v.profile=prof;v.engineRunning=true;v.range='D';v.vz=speed;
        v.rpm=prof.idleRPM;v.cgOffset=(prof.frontFraction-.5f)*prof.wheelbase;
        int wheelPivotCnt[4]{};
        glm::vec3 wheelPivotAccum[4]{};
        float wheelRadMax[4]{};
""" + section(src,'    const f32 rearTurnRad','    // Seat imported wheels on the real street')+r"""
        for(auto& w:v.wheels){w.grounded=true;w.omega=speed/w.radius;}
        VehicleInput cmd{}; cmd.brake=1;
        int reverse=-1;
        for(int i=0;i<960;++i){
            integrate(v,cmd,1.f/240);
            if(v.range=='R' && reverse<0) reverse=i;
        }
        float back=v.vz;
        cmd.brake=0;cmd.throttle=1;
        for(int i=0;i<1440;++i) integrate(v,cmd,1.f/240);
        printf("car %d from %.0f m/s reverse tick %d reverse %.2f drive %.2f\n",int(prof.kind),speed,reverse,back,v.vz);
        if(reverse<0 || !(back<-.5f && v.vz>.5f && v.range=='D')) ++errors;
    }
    for(auto prof:{makeSupraProfile(),makeRav4Profile(),makeWillysProfile()})
    for(auto mode:{handling::Mode::Street,handling::Mode::Sport})
    for(float speed:{18.f,30.f,40.f}) for(float sign:{-1.f,1.f}){
        DrivableVehicle v{}; v.profile=prof; v.engineRunning=true;v.range='D';
        v.vz=speed; v.gear=speed>32?3:2;v.rpm=3600;v.cgOffset=(prof.frontFraction-.5f)*prof.wheelbase;
        v.handlingState.mode=mode;
        int wheelPivotCnt[4]{};
        glm::vec3 wheelPivotAccum[4]{};
        float wheelRadMax[4]{};
""" + section(src,'    const f32 rearTurnRad','    // Seat imported wheels on the real street')+r"""
        for(auto& w:v.wheels){w.grounded=true;w.omega=speed/w.radius;}
        float peak=0,held=0,exit=0,avg=0,minSpeed=speed;
        for(int i=0;i<1440;++i){
            VehicleInput u{};
            u.handbrake=i>=36 && i<108;
            u.steer=sign*(i<168?1.f:i<840?.77f:0.f);
            u.throttle=i<108?.18f:i<840?1.f:.35f;
            integrate(v,u,1.f/240);
            exit=-sign*std::atan2(v.vx,v.vz)*57.29578f;
            if(!std::isfinite(exit)) return 11;
            peak=std::max(peak,std::abs(exit));
            if(i>=240 && i<840){minSpeed=std::min(minSpeed,std::hypot(v.vx,v.vz));held+=float(exit>20)/240.f;avg+=exit/600.f;}
        }
        if((speed>=30 && minSpeed<speed*.50f) || held<1.9f || avg<(mode==handling::Mode::Street?25.f:35.f) || peak>55 ||
           std::abs(exit)>3.f) ++errors;
        printf("C%d M%d %+.0f peak %.2f avg %.2f held %.2f exit %.2f minSpeed %.2f\n",int(prof.kind),int(mode),sign*speed,peak,avg,held,exit,minSpeed);
    }
    for(auto mode:{handling::Mode::Street,handling::Mode::Sport}){
        handling::State state{};
        state.mode=mode;
        auto turn=[&](float steer,bool hand,float beta){
            return handling::update(state,1.f/240,25*std::tan(beta),25,0,steer,.65f,.9f,hand,true,true,true);
        };
        for(int i=0;i<200;++i) turn(1,i<60,-.4f);
        for(int i=0;i<16;++i) turn(-.65f,false,-.4f);
        if(state.turn<=0 || state.targetBeta>=0) return 31;
        float prev=state.targetBeta;
        for(int i=0;i<320;++i){
            turn(-1,i<40,i<150?-.4f:.4f);
            if(std::abs(prev-state.targetBeta)>1.321f/240) return 32;
            prev=state.targetBeta;
        }
        if(state.turn>=0 || state.targetBeta<.50f) return 33;
    }
    for(auto prof:{makeSupraProfile()}){
        float dry=0;
        for(float water:{0.f,1.f}){
            DrivableVehicle v{};v.profile=prof;v.vz=36;v.range='D';v.gear=3;v.rpm=3600;
            v.cgOffset=(prof.frontFraction-.5f)*prof.wheelbase;
            int wheelPivotCnt[4]{};glm::vec3 wheelPivotAccum[4]{};float wheelRadMax[4]{};
""" + section(src,'    const f32 rearTurnRad','    // Seat imported wheels on the real street')+r"""
            for(auto& w:v.wheels){w.grounded=true;w.omega=36/w.radius;w.film=water;}
            VehicleInput brakes{};brakes.brake=1;
            for(int i=0;i<360;++i) integrate(v,brakes,1.f/240);
            if(!water) dry=v.vz;
            else{
                printf("wet brake speed %.3f dry %.3f m/s after 1.5s\n",v.vz,dry);
                if(!(v.vz>dry+.5f && v.vz<36)) return 34;
            }
        }
    }
    printf("PASS fresh handbrake transition and wet braking\n");
    TireTraces trace;
    for(int i=0;i<300;++i){
        trace.advance(.03f);
        trace.sample(0,{i*.3f,0,0},15000,.13f,.03f,true);
        trace.sample(1,{0,0,0},15000,.13f,.03f,false);
    }
    if(trace.cursor!=299 || trace.gpu[0].extra.x!=TireTraces::clouds) ++errors;
    // Low slip can leave a mark without vapor. Each cloud must have enough
    // space in the ring to live out its entire lifetime even with four tires.
    TireTraces marks;
    for(int i=0;i<300;++i) {
        marks.advance(.03f);
        marks.sample(0,{i*.3f,0,0},6000,.13f,.03f,true);
    }
    if(marks.cursor!=299 || marks.puff!=0) ++errors;
    for(int rate:{30,60,120,240}){
        TireTraces t;
        for(int frame=0;frame<5*rate;++frame) {
            t.advance(1.f/rate);
            for(unsigned w=0;w<4;++w){
                const auto index=TireTraces::vapor+t.puff%TireTraces::clouds;
                const auto before=t.puff;
                const float old=t.gpu[index].posRadius.w;
                t.sample(w,{frame*24.f/rate,0,float(w)},46000,.13f,1.f/rate,true);
                if(before!=t.puff) {
                    if(before>=TireTraces::clouds && t.time-old<1.45f) ++errors;
                    if(t.gpu[index].params.x!=1.f) ++errors;
                }
            }
        }
        if(t.puff<=TireTraces::clouds) ++errors;
    }
    trace.advance(2);
    if(trace.gpu[0].extra.x!=0 || trace.gpu[0].params.y!=128) ++errors;
    trace.advance(33);
    if(trace.gpu[0].params.y!=0) ++errors;
    for(float a:{-2.f,0.f,1.f}) for(float b:{-2.f,.4f,1.f}) for(float wind:{-20.f,0.f,20.f}){
        float speed=-12,spin=1.5f;
        auto j=vehicle_dynamics::collide(-speed-a*spin,wind+b*spin,1+a*a,1+b*b,a*b,.46f);
        float energy=speed*speed+wind*wind+spin*spin;
        speed+=j.normal;wind+=j.tangent;spin+=a*j.normal+b*j.tangent;
        if(speed*speed+wind*wind+spin*spin>energy+.001f) ++errors;
    }
    FILE* fp=fopen(R"(PANEL_FILE)","rb");
    char name[80]; int all=0,cut=0;
    while(fp && fread(name,80,1,fp)){
        MeshData mesh;unsigned n,m;
        fread(&n,4,1,fp);fread(&m,4,1,fp);
        mesh.positions.resize(n);mesh.indices.resize(m);
        for(auto& v:mesh.positions) fread(&v,12,1,fp);
        fread(mesh.indices.data(),4,m,fp);
        mesh.vertices.resize(n);
        for(unsigned i=0;i<n;++i) mesh.vertices[i].position=mesh.positions[i];
        PanelBody body;
        body.bind(mesh,glm::vec3(1));
        body.skin(mesh);
        if(glm::distance(mesh.vertices[0].position,mesh.positions[0])>1e-6f) return 9;
        body.impact(mesh.positions[0],{0,0,.12f},.45f);
        // Exhaustive reference with no cell-box rejection or parallel reduction.
        std::vector<float> influence(body.nodes.size(),0.f);
        for(const auto& cell:body.cells)for(auto i:cell.vertices){
            const auto p=mesh.positions[i];
            auto d=p-mesh.positions[0];
            float strength=1-glm::dot(d,d)/(.45f*.45f);
            if(strength<=0)continue;
            for(unsigned j=0;j<8;++j){
                auto c=glm::vec3(float(j&1),float((j>>1)&1),float((j>>2)&1));
                float attenuation=std::max(.1f,1-.65f*glm::length((p-cell.origin)/body.spacing-c));
                auto& r=influence[cell.ids[j]];
                r=std::max(r,strength*strength*attenuation);
            }
        }
        for(size_t i=0;i<influence.size();++i)
            if(std::abs(influence[i]-body.weights[i])>1.e-6f)return 93;
        auto slow=body, fast=body;
        auto eager=body, deferred=body;
        for(int k=0;k<27;++k){
            const float dt=k<17?.0039f:.0041f;
            eager.advance(dt);
            deferred.enqueueStep(dt);
            if(k==9 || k==22){
                for(auto b:{&eager,&deferred}) b->impact(mesh.positions[0],{.01f,0,-.02f},.21f);
            }
        }
        deferred.flushSteps();
        if(eager.ticks!=deferred.ticks || eager.carry!=deferred.carry) return 91;
        for(size_t i=0;i<eager.nodes.size();++i){
            const auto& a=eager.nodes[i];
            const auto& b=deferred.nodes[i];
            if(a.d!=b.d || a.v!=b.v || a.plastic!=b.plastic) return 92;
        }
        for(int k=0;k<140;k++) body.step(1.f/240);
        for(int k=0;k<60;k++) fast.advance(.01f);
        for(int k=0;k<20;k++) slow.advance(.03f);
        if(!slow.dirty || !fast.dirty || slow.ticks || fast.ticks) return 11;
        for(size_t i=0;i<body.nodes.size();++i){
            // Same integration sequence at two presentation cadences, 1 micron tolerance.
            if(glm::distance(body.nodes[i].d,slow.nodes[i].d)>1e-6f ||
               glm::distance(body.nodes[i].d,fast.nodes[i].d)>1e-6f) return 12;
        }
        body.skin(mesh);
        if(body.dirty)return 13;
        glm::vec3 lo(1e30f), hi(-1e30f);
        for(auto& v:mesh.vertices){lo=glm::min(lo,v.position);hi=glm::max(hi,v.position);}
        if(lo!=mesh.aabbMin || hi!=mesh.aabbMax) return 93;
        float bend=glm::distance(mesh.vertices[0].position,mesh.positions[0]);
        if(!(bend>.005f && bend<=.321f)) {printf("bend failure %.5f\n",bend); ++errors;}
        for(auto& node:body.nodes) if(!(glm::length(node.v)<.06f)) {
            printf("settling failure %.5f %s\n",glm::length(node.v),name);
            return 10;
        }
        mesh.vertices.clear();
        for(unsigned sample=0;sample<5;++sample){
        auto parts=mesh_break::split(mesh,glm::mat4(1),mesh.positions[sample*n/5],6);
        ++all;
        if(parts.empty()) {printf("uncut %s %u\n",name,m/3);continue;}
        ++cut;
        for(auto& part:parts) for(auto& v:part) if(!std::isfinite(glm::length(v.position))) return 8;
        }
    }
    printf("source cuts %d/%d, drivetrain, traces and contact failures %d\n",cut,all,errors);
    return errors || !all || cut!=all;
}
"""
(out/'drive_fracture.cpp').write_text(code.replace('PANEL_FILE',str(file)),encoding='utf8')
rule=ninja.split('\\vehicle_sim.cpp.obj: CXX_COMPILER',1)[1].split('\n\n')[0]
flags=' '.join(l.split(' = ')[1] for l in rule.splitlines() if l.startswith(('  DEFINES','  INCLUDES')))
run(f'{dev} && cl /O2 /nologo /EHsc /std:c++20 /utf-8 /DNDEBUG /MD /bigobj /Gy {flags} "{out}/drive_fracture.cpp" /Fo"{out}/drive_fracture.obj" /Fe"{out}/drive_fracture.exe" /link /OPT:REF && "{out}/drive_fracture.exe"','drive_fracture',root/'build-fast')
print((out/'drive_fracture.log').read_text(errors='replace')[-900:])
