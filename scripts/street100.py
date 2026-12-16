"""Private cost probes. Never publish diagnostic shader copies."""
import argparse
import json
import os
import shutil
import statistics as st
from unittest.mock import patch
from audit_street_gi import one, agent
import profile_street_detail as detail

work = agent.root/'out/street100'


def diagnostic(d):
    # One uniform variant per frame. Timings are resolved on the next submission.
    name = d/'common.glsl'
    text = name.read_text()
    key = 'bool evalDynamicLightSample('
    text = one(text,key,'''uint costProbe() {
        uint n = uSettings.frameIndex;
        if (n < 40u) return 0u;
        return (n & 7u) ^ ((n >> 3u) & 7u);
    }
    '''+key)
    text = one(text,'if (dl.colorIntensity.w <= 1e-4)', 'if (costProbe()==1u || dl.colorIntensity.w <= 1e-4)')
    name.write_text(text)
    name = d/'isla_marine.glsl'
    text = name.read_text()
    for sig,code in [('float marinePath(vec3 origin, vec3 dir) {','if (costProbe()==2u) return 0.;'),
                     ('float cloudSunRay(vec3 receiver,vec3 lightDir) {','if (costProbe()==3u) return 1.;')]:
        text = one(text,sig,sig+'\n    '+code)
    name.write_text(text)
    name = d/'rt_shared.glsl'
    text = name.read_text()
    for sig in ('bool traceShadowOpaque(vec3 origin, vec3 dir, float maxDist) {',
                'bool traceShadow(vec3 origin, vec3 dir, float maxDist) {'):
        text = one(text,sig,sig+'\n    if (costProbe()==4u) return true;')
    text = one(text,'uint rFlags = forceOpaque ?', 'uint rFlags = (forceOpaque || costProbe()==5u) ?')
    name.write_text(text)
    name = d/'subpath_diffuse.glsl'
    text = name.read_text()
    key = 'bool forceOpaque = (diffuseCount >= 2u);'
    text=one(text,key,key+'''
        if (costProbe()==6u && diffuseCount>0u) break;''')
    key='vec3 V = -rd;'
    text=one(text,key,'if(costProbe()==7u) break;\n        '+key)
    name.write_text(text)


def breakdown(folder):
    rows = [dict((k,float(v)) for k,v in [x.split('=') for x in l.split()])
            for l in (folder/'profile.txt').read_text().splitlines()]
    result={}
    for i,label in enumerate('full light sky beam shadow opaque first hit'.split()):
        block=[r for n,r in enumerate(rows) if n>40 and ((((n-1)&7)^(((n-1)>>3)&7))==i)]
        result[label]=[round(st.median(r[k] for r in block),3) for k in
                       ('PathTrace_GI_RT','ReSTIR_DI_Spat','PathTrace_Spec_RT','GBufferRT_Pipe')]
    print(result,flush=True)
    (folder/'cost.json').write_text(json.dumps(result,indent=2))


def run(kind,frames,walk):
    before=agent.snapshot
    cache=agent.private_pipeline_cache
    def snapshot(folder,working):
        host=before(folder,working)
        if kind=='probe':
            diagnostic(folder/'shaders')
        elif kind not in ('base','compute','work'):
            variant(folder,host,kind)
        return host
    def readonly(build,folder,*,save=False):
        if not save: return cache(build,folder)
    with patch.dict(os.environ),patch.object(agent,'snapshot',snapshot),patch.object(agent,'private_pipeline_cache',readonly):
        if kind in ('device','auto','host'):os.environ['IV_BUFFER_MODE']=kind
        if kind=='compute':os.environ['AETHER_DISABLE_RT_GI']='1'
        folder=agent.run(argparse.Namespace(name='cost'+kind+('Walk' if walk else 'Fixed'),walk=walk,avatar=True,
             profile='play',solo_profile=True,preset=32,frames=frames,working_shaders=kind=='work'))
    if kind=='probe':breakdown(folder)
    return folder


def variant(folder,host,kind):
    if kind=='previous':
        old=agent.BUILD/'previous-studio'/agent.STUDIO.name
        if agent.digest(old)!='b1b6247b7bbc890230db250f0e0f50f1477fba38f4748a2e3ef487ab6cd840ae':
            raise RuntimeError('Previous Studio has rotated')
        shutil.copy2(old,host)
        return
    if kind=='lean':
        # Diagnostics for this fixed dry, sunny, emissive-free RR workload only.
        # A production pipeline must gate all of these predicates at dispatch.
        d=folder/'shaders'
        def bake(text):
            for src,dst in [
                    ('uSettings.accumFrameCount','1u'),('uSettings.emissiveCount','0u'),
                    ('uSettings.particleEmitterCount','0u'),('uSettings.envMapParams.z','(-2.0)'),
                    ('uSettings.weatherFx.x','0.0'),('uSettings.dynamicLightCount','1u'),
                    ('(uSettings.flags & RF_DLSS_RR)','1u'),('(uSettings.flags & RF_RESTIR_GI)','0u'),
                    ('(uSettings.flags & RF_PYRO_VOL_ACTIVE)','0u'),
                    ('authoredDiffuseDiskEnabled(mat, sTmp)','false'),
                    ('bool hasSun = (uSettings.sunDirIntensity.w > 0.01 && sunDir.y > -0.02);','bool hasSun = true;'),
                    ('if (materials[matId].proceduralType != 0u)', 'if (false)')]:
                text=text.replace(src,dst)
            return text
        p=d/'pathtrace_gi_body.glsl'
        text=bake(p.read_text())
        for lib in ['sky.glsl','rt_shared.glsl','isla_marine.glsl','subpath_diffuse.glsl','procedural_materials.glsl']:
            text=one(text,'#include "'+lib+'"',bake((d/lib).read_text()))
        p.write_text(text)
        return
    if kind in ('device','auto','host'):
        shutil.copy2(work/'buffers.exe',host)
        return
    raise ValueError(kind)


def buffers(src):
    text=src.read_text(encoding='utf-8-sig')
    if src.name=='vk_resources.cpp':
        key='if (hostVisible) {'
        return one(text,key,key+'''
        if (const char* mode=std::getenv("IV_BUFFER_MODE")) {
            if (*mode=='d') aci.usage = VMA_MEMORY_USAGE_AUTO_PREFER_DEVICE;
            if (*mode=='h') aci.usage = VMA_MEMORY_USAGE_AUTO_PREFER_HOST;
        }''')
    key='updateSceneBuffers(scene, camera, settings, totalTime, dt);'
    return one(text,key,key+'''
    if (m_frameIndex==64u) {
        auto inspect=[&](const char* name, GpuBuffer& buf) {
            VmaAllocationInfo info{};
            vmaGetAllocationInfo(m_ctx.allocator(), buf.allocation, &info);
            VkMemoryPropertyFlags flags=0;
            vmaGetAllocationMemoryProperties(m_ctx.allocator(),buf.allocation,&flags);
            AETHER_INFO("Storage", "%s type=%u flags=%x device=%u size=%llu",name,info.memoryType,flags,
                        unsigned(flags & VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT), (unsigned long long)info.size);
        };
        inspect("material",m_materialSSBO);
        inspect("instance",m_instanceSSBO);
        inspect("lights",m_dynamicLightSSBO);
        inspect("cache",m_radianceCacheSSBO);
        inspect("camera",m_cameraUBO);
        inspect("settings",m_settingsUBO);
    }''')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('kinds',nargs='+')
    p.add_argument('--walk',action='store_true')
    p.add_argument('--frames',type=int,default=170)
    a=p.parse_args()
    for k in a.kinds:
        if k=='buffers':
            detail.build(work/'buffers',work/'buffers.exe',buffers,['vk_resources','renderer_frame'])
            continue
        run(k,a.frames,a.walk)
