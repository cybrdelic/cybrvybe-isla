"""Offline byte comparison for every clustered triangle and the GI bucket policy."""
from pathlib import Path
import subprocess
import struct
from audit_street_bounds import readpack,pack,base,dest

test=dest/'parity'
test.mkdir(parents=True,exist_ok=True)
shapes,*_=readpack()
with (test/'input.dat').open('wb') as out,pack.open('rb') as f:
    for name,dynamic,alpha,bounds,nt,offset,nv in shapes:
        if dynamic or alpha or nt>200000 or not (name=='T | Palm collars' or name.endswith('Side courts, stalls and alleys.001')):
            continue
        b=name.encode()
        out.write(struct.pack('<3I',len(b),nv,3*nt))
        out.write(b)
        f.seek(offset)
        out.write(f.read(64*nv+12*nt))
shader=(base/'shaders/subpath_diffuse.glsl').read_text()
claim=shader[shader.index('uint claimDiffuseCell'):shader.index('void traceDiffuseSubpath')]
alternate=shader[shader.index('uint alternateRadianceIndex'):shader.index('uint diffuseRadianceIndex')]
mesh=(base/'src/scene/mesh.cpp').read_text()
bounds=mesh[mesh.index('void computeBounds'):mesh.index('\n}',mesh.index('void computeBounds'))+2]
source=r'''
#include "gpu/street_clusters.hpp"
#include <cassert>
#include <cstdio>
#include <algorithm>
#include <fstream>
#include <array>
#include <cstring>
namespace aether {
//BOUNDS
using uint=unsigned;
struct {glm::vec3 envMapParams;}uSettings;
struct Tag { uint keyTag; } radCache[RADIANCE_CACHE_SIZE];
uint atomicCompSwap(uint& value,uint expected,uint next){
    uint prev=value;
    if(value==expected)value=next;
    return prev;
}
//CACHE
using Triangle=std::array<unsigned char,3*sizeof(VertexGPU)>;
void collect(const MeshData& mesh,std::vector<Triangle>& out){
    for(size_t i=0;i<mesh.indices.size();i+=3){
        auto& t=out.emplace_back();
        for(unsigned j=0;j<3;j++){
            auto& v=mesh.vertices.at(mesh.indices.at(i+j));
            assert(glm::all(glm::greaterThanEqual(v.position,mesh.aabbMin)));
            assert(glm::all(glm::lessThanEqual(v.position,mesh.aabbMax)));
            std::memcpy(t.data()+j*sizeof(v),&v,sizeof(v));
        }
    }
}
}
using namespace aether;
int main(){
    std::ifstream file("input.dat",std::ios::binary);
    unsigned n,nv,ni;
    size_t groups=0,parts=0,tris=0;
    while(file.read((char*)&n,4)){
        file.read((char*)&nv,4);
        file.read((char*)&ni,4);
        MeshData mesh;
        mesh.name.resize(n);
        file.read(mesh.name.data(),n);
        mesh.vertices.resize(nv);
        mesh.indices.resize(ni);
        file.read((char*)mesh.vertices.data(),nv*sizeof(VertexGPU));
        file.read((char*)mesh.indices.data(),ni*sizeof(u32));
        assert(file);
        computeBounds(mesh);
        std::vector<MeshData> tiles;
        if(!isla_vista::streetClusters(mesh,tiles))continue;
        std::vector<Triangle> a,b;
        collect(mesh,a);
        for(const auto& t:tiles)collect(t,b);
        std::sort(a.begin(),a.end());
        std::sort(b.begin(),b.end());
        assert(a==b);
        ++groups; parts+=tiles.size(); tris+=a.size();
        tiles.clear();
        mesh.dynamic=true; assert(!isla_vista::streetClusters(mesh,tiles));
        mesh.dynamic=false; mesh.alphaTested=true; assert(!isla_vista::streetClusters(mesh,tiles));
        mesh.alphaTested=false; mesh.indices[0]=nv; assert(!isla_vista::streetClusters(mesh,tiles));
    }
    assert(groups>0);
    uSettings.envMapParams.z=-2;
    for(uint i=0;i<RADIANCE_CACHE_SIZE;i++){
        uint key=(i*2654435761u)|1u,other=key^2u;
        uint j=alternateRadianceIndex(i,key);
        assert(i!=j && j<RADIANCE_CACHE_SIZE);
        for(uint a : {0u,key,other})for(uint b : {0u,key,other}){
            radCache[i].keyTag=a;
            radCache[j].keyTag=b;
            uint k=i;
            auto tag=claimDiffuseCell(k,key);
            bool ok=tag==0||tag==key;
            assert(ok==(a!=other||b!=other));
            assert(!ok || radCache[k].keyTag==key);
            assert(!a || radCache[i].keyTag==a);
            assert(!b || radCache[j].keyTag==b);
            if(b==key && a==0)assert(k==j && !radCache[i].keyTag);
        }
        uSettings.envMapParams.z=0;
        radCache[i].keyTag=other;
        radCache[j].keyTag=0;
        uint k=i;
        assert(claimDiffuseCell(k,key)==other && k==i && !radCache[j].keyTag);
        uSettings.envMapParams.z=-2;
    }
    std::printf("PASS %zu groups, %zu pieces, %zu triangles, %u bucket cases\n",groups,parts,tris,10*RADIANCE_CACHE_SIZE);
}
'''
(test/'check.cpp').write_text(source.replace('//BOUNDS',bounds).replace('//CACHE',(alternate+claim).replace('inout uint home','uint& home')))
graph=(base/'build-fast/build.ninja').read_text().split('vk_accel.cpp.obj: CXX_COMPILER',1)[1].split('\n\n')[0]
flags=' '.join(line.split(' = ')[1] for line in graph.splitlines() if line.startswith(('  INCLUDES','  DEFINES')))
with (test/'compile.log').open('w') as log:
    subprocess.run(r'call C:\VSBuildTools\Common7\Tools\VsDevCmd.bat -arch=x64 -host_arch=x64 >nul && cl /nologo /EHsc /O2 /std:c++20 /MD '+flags+' /UNDEBUG check.cpp',cwd=test,shell=True,check=True,stdout=log,stderr=subprocess.STDOUT)
subprocess.run([str(test/'check.exe')],cwd=test,check=True)
