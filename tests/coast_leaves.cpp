#include "scene/isla_vista/breeze.hpp"
#include <fstream>
#include <iostream>
#include <chrono>
using namespace aether;
using namespace aether::isla_vista;
int main() {
    MeshData mesh;
    std::ifstream f("leaf.bin",std::ios::binary);
    glm::vec3 v;
    while(f.read(reinterpret_cast<char*>(&v),12)){
        VertexGPU p; p.position=v; mesh.vertices.push_back(p);
    }
    if(mesh.vertices.empty() || mesh.vertices.size()%85)return 2;
    Leaflets state;
    Breeze b{Breeze::Palm,mesh.vertices[2].position,glm::vec3(1,0,0)};
    auto eye=b.pivot+glm::vec3(0,0,3);
    auto before=mesh.vertices;
    float maxErr=0,rootErr=0,tip=0;
    for(int i=0;i<60;++i){
        flexPinnae(mesh,state,b,eye,i/60.f,1.f/60.f,3.6f);
        for(size_t k=0;k<before.size();k+=85){
            for(int j=0;j<5;++j)rootErr=std::max(rootErr,glm::distance(before[k+j].position,mesh.vertices[k+j].position));
            for(int j=7;j<85;j+=5){
                auto len=[&](auto& a){return glm::distance(a[k+j].position,a[k+j-5].position);};
                maxErr=std::max(maxErr,std::abs(len(before)-len(mesh.vertices)));
            }
            tip=std::max(tip,glm::distance(before[k+82].position,mesh.vertices[k+82].position));
        }
        if(i==59){
            std::ofstream out("bent.bin",std::ios::binary);
            for(auto& p:mesh.vertices)out.write(reinterpret_cast<char*>(&p.position),12);
        }
    }
    std::cout<<"leaflets "<<before.size()/85<<" max_root_m "<<rootErr<<" max_segment_error_m "<<maxErr<<" max_tip_m "<<tip<<"\n";
    for(int run=0;run<3;run++){
        auto start=std::chrono::steady_clock::now();
        for(int i=0;i<90;++i) flexPinnae(mesh,state,b,eye,i/60.f,1.f/60.f,3.6f);
        std::cout<<"microseconds_per_frond "<<std::chrono::duration<double,std::micro>(std::chrono::steady_clock::now()-start).count()/90<<"\n";
    }
    auto checkRest=[&](){for(size_t i=0;i<before.size();++i)if(before[i].position!=mesh.vertices[i].position)return false;return true;};
    for(int i=0;i<200;++i) flexPinnae(mesh,state,b,eye,i/60.f,1.f/60.f,0.f);
    if(!checkRest() || state.bent)return 4;
    flexPinnae(mesh,state,b,eye,0,.05f,9.f);
    flexPinnae(mesh,state,b,eye+glm::vec3(0,0,10),.05f,.05f,9.f);
    return rootErr==0.f && maxErr<2.e-5f && tip>.001f && checkRest()?0:5;
}
