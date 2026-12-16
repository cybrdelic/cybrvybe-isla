"""Run two private Studio scenes under the existing exclusive profiling lease.
The temporary host adds a private Sponza registration and observes inputs once.
No writes to shared assets, shaders, executables or pipeline donors.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
from unittest.mock import patch

import studio_agent as agent
import profile_street_detail as detail
from audit_street_gi import one

work=agent.root/'out/integration-audit'
exe=work/'inspect.exe'
probe=r'''
    if (m_frameIndex == 64u) {
        AETHER_INFO("Integration","flags=%u w=%u h=%u samples=%u bounces=%u env=%g sun=%g sky=%g ev=%g bloom=%g tone=%u lights=%u emit=%u textures=%u materials=%u meshes=%u",
            sUbo.flags,sUbo.width,sUbo.height,sUbo.accumFrameCount,sUbo.maxBounces,
            sUbo.envMapParams.z,sUbo.sunDirIntensity.w,sUbo.skyExposure,sUbo.exposureEV100,
            sUbo.bloomStrength,sUbo.toneMapper,sUbo.dynamicLightCount,sUbo.emissiveCount,
            unsigned(scene.textures().size()),unsigned(scene.materials().size()),unsigned(scene.meshes().size()));
        struct Use {unsigned n=0, tris=0, alpha=0, omm=0, dynamic=0, primary=0, secondary=0, shadow=0;};
        std::vector<Use> counts(scene.materials().size());
        for (auto e : scene.registry().view<MeshRenderer>()) {
            auto& mr=scene.registry().get<MeshRenderer>(e);
            if(!mr.visible || mr.meshId>=scene.meshes().size())continue;
            auto& c=counts.at(mr.materialId);
            auto& mesh=scene.meshes()[mr.meshId];
            unsigned nt=unsigned(mesh.indices.size()/3);
            ++c.n; c.tris+=nt;
            if(mr.primaryVisible)c.primary+=nt;
            if(mr.secondaryVisible)c.secondary+=nt;
            if(mr.castShadows)c.shadow+=nt;
            if(mesh.alphaTested)c.alpha+=nt;
            if(mesh.dynamic)c.dynamic+=nt;
            if(mr.meshId<m_accel.meshes().size() && m_accel.meshes()[mr.meshId].omm)c.omm+=nt;
        }
        for(unsigned i=0;i<counts.size();++i) {
            auto& c=counts[i]; auto& entry=scene.materials()[i]; auto& m=entry.gpu;
            AETHER_INFO("Coverage","id=%u n=%u tris=%u alpha=%u omm=%u dynamic=%u primary=%u secondary=%u shadow=%u albedo=%d normals=%d mr=%d emissive=%d proc=%u authored=%u flags=%g metal=%g rough=%g coat=%g sheen=%g transmission=%g sss=%g normalStrength=%g name=%s",
                i,c.n,c.tris,c.alpha,c.omm,c.dynamic,c.primary,c.secondary,c.shadow,
                m.albedoTex,m.normalTex,m.mrTex,m.emissiveTex,m.proceduralType,m.gltfAuthored,m.flags,m.metallic,m.roughness,m.clearcoat,m.sheen,m.transmission,m.subsurfaceColor.w,m.normalStrength,entry.name.c_str());
        }
    }
'''
def instrument(src):
    text=src.read_text(encoding='utf-8-sig')
    if src.name=='app_entry.cpp':
        # Sponza normally has no private Studio registration. Retain the same
        # ID isolation test and the same foreground-preemption watcher.
        key='if (interactiveMode && !sceneExplicit && gltfPath.empty()) {'
        text=one(text,'auto& session = transfer.session;', '''auto& session = transfer.session;
    if (privateSession && sceneId==ShowcaseSceneId::Sponza && std::getenv("IV_AUDIT_SPONZA") && !session.attach()) return 3;''')
        return one(text,key,'''if (privateSession && interactiveMode && std::getenv("IV_AUDIT_SPONZA")) {
        sceneId = ShowcaseSceneId::Sponza;
        initialCamPreset = -1;
    }
    '''+key)
    key='std::memcpy(m_settingsUBO.mapped, &sUbo, sizeof(RenderSettingsUBO));'
    return one(text,key,probe+key)


# The attribution build has its own larger readback buffer. Use only for
# counters or retry attribution. Never compare its FPS to the observer build.
def attribution(src):
    from audit_street_gi import host
    if src.name=='app_entry.cpp':return instrument(src)
    text=host(src)
    if src.name!='renderer_frame.cpp':return text
    key='prepareDlssFeature(settings);'
    return one(text,key,'''{
        static bool failed=false;
        auto start=street_perf::Clock::now();
        bool skip=std::getenv("IV_AUDIT_RETRY") && failed && (m_frameIndex%4==1 || m_frameIndex%4==2);
        if (!skip) {
            prepareDlssFeature(settings);
            failed=!m_dlssActiveThisFrame;
        }
        street_perf::append("attempt",skip ? 0.0 : 1.0);
        street_perf::append("feature",street_perf::elapsed(start,street_perf::Clock::now()));
    }''')

metrics=['pixels','sky','surfaces','authored','albedo','normal','mr','triple','grad','macro','thin','glass','coat','sheen','sss','leaf','specLike','micro','toksvig','normalReads','mappedGrad','near','dynamic']
def coverage(folder):
    # Count primary material inputs at first intersection. For transparency
    # stacks, actual helper calls below include every layer.
    f=folder/'shaders/gbuffer_body.glsl'
    text=f.read_text()
    def count(name,condition='true'):
        return ('if ('+condition+') atomicAdd(radCache[RADIANCE_CACHE_SIZE+'+
                str(metrics.index(name))+'u].sampleCount,1u);\n')
    key='uint seed = uint(px.x)'
    text=one(text,key,count('pixels')+key)
    key='if (!hit.hit) {'
    text=one(text,key,key+count('sky'))
    key='MaterialGPU mat = materials[hit.materialId];'
    tags={'surfaces':'true','authored':'(mat.gltfAuthored & 1u)!=0u','albedo':'mat.albedoTex>=0',
          'normal':'mat.normalTex>=0','mr':'mat.mrTex>=0',
          'triple':'mat.albedoTex>=0 && mat.normalTex>=0 && mat.mrTex>=0',
          'grad':'hitHasGrad','macro':'mat.proceduralType==9u','thin':'mat.flags>0.15',
          'glass':'mat.transmission>0.7','coat':'mat.clearcoat>0.0','sheen':'mat.sheen>0.0',
          'sss':'mat.subsurfaceColor.w>0.0','dynamic':'hit.isDynamic','near':'hit.t<2.2',
          'leaf':'uSettings.envMapParams.z < -1.5 && (mat.flags==.19 || mat.flags==.25 || mat.flags==.30 || mat.flags==.38)'}
    text=one(text,key,key+'\n'+''.join(count(*p) for p in tags.items()))
    key='vec3 primaryAlbedo ='
    text=one(text,key,count('specLike','isSpecularLike')+key)
    helper=(f.parent/'rt_shared.glsl').read_text()
    for key,name in [('surf.albedo *= (1.0 - clamp(normDev','micro'),('surf.roughness = sqrt(min(1.0, surf.roughness * surf.roughness + toksvigFade','toksvig'),('float normDev = max(0.0, 1.0 - max(0.0, dot(surf.normal, h.normal)))','normalReads')]:
        assert helper.count(key)==2,key
        helper=helper.replace(key,count(name)+key)
    key='vec3 nTex = textureGrad(uTextures[nonuniformEXT(mat.normalTex)]'
    helper=one(helper,key,count('mappedGrad')+key)
    # Instrument just the G-buffer so the helper counters exclude GI and specular.
    f.write_text(one(text,'#include "rt_shared.glsl"',helper))

# Control only. Reapply an explicit requested editor scale after the last
# environment preset. In the second arm, count Breeze as a moving transform.
# All scene meshes, transforms, masks, shaders and materials are unchanged.
def control(src):
    if src.name=='vk_accel.cpp':
        text=src.read_text(encoding='utf-8-sig')
        text=one(text,'auto maskFor=[&]', '''const bool includeWind=std::getenv("IV_AUDIT_WIND")!=nullptr;
    auto maskFor=[&]''')
        return one(text,'if(wind){','if(wind){\n                range.dynamic |= includeWind;')
    text=instrument(src)
    if src.name!='app_entry.cpp':return text
    return one(text,'    GameplayController controller;', '''    if (privateSession && renderScaleOverride>0) settings.renderScale=renderScaleOverride;
    GameplayController controller;''')

def run(mode,frames,probe_mode=False):
    gi=mode in ('sponzawidegi','sponzagi')
    if gi:
        from audit_street_gi import instrument as count_gi,metrics as ray_metrics
        probe_mode=True
    before=agent.snapshot
    cache=agent.private_pipeline_cache
    def snapshot(folder,working):
        dest=before(folder,working)
        shutil.copy2(work/'control.exe' if mode.startswith('control') else work/'attribution.exe' if probe_mode else exe,dest)
        if mode=='sponzawideold':
            from audit_sponza_orbit import historical
            historical(folder)
        if gi:count_gi(folder/'shaders','count')
        elif probe_mode and not mode.startswith('isla'):coverage(folder)
        return dest
    def read_only(build,folder,*,save=False):
        if not save: return cache(build,folder)
    sp=mode.startswith('sponza')
    # Only supply the existing interactive --scale switch to matched runs.
    original=agent.sp.Popen
    def launch(cmd,*args,**kwargs):
        if mode.startswith('sponzawide') and '--capture-on-exit' in cmd:
            cmd=list(cmd)
            cmd[cmd.index('--width')+1]='1600'
            cmd[cmd.index('--height')+1]='900'
            if mode=='sponzawidenosleep':cmd.append('--no-reflex')
            if mode=='sponzawide3':cmd.extend(['--preset','high','--scale','0.5'])
        if mode in ('sponza58','sponza3','isla58','control','controlwind') and '--capture-on-exit' in cmd:
            cmd=[*cmd,'--scale','0.58']
            if mode=='sponza3':cmd.extend(['--preset','high'])
        return original(cmd,*args,**kwargs)
    with patch.object(agent,'snapshot',snapshot),patch.object(agent,'private_pipeline_cache',read_only),patch.dict(os.environ),patch.object(agent.sp,'Popen',launch):
        os.environ.pop('IV_AUDIT_SPONZA',None)
        os.environ.pop('IV_AUDIT_RETRY',None)
        os.environ.pop('IV_AUDIT_WIND',None)
        if mode=='controlwind':os.environ['IV_AUDIT_WIND']='1'
        if mode=='isla' and probe_mode:os.environ['IV_AUDIT_RETRY']='1'
        if sp: os.environ['IV_AUDIT_SPONZA']='1'
        folder=agent.run(argparse.Namespace(name=('coverage' if probe_mode else 'integration')+mode.title(),walk=False,avatar=mode=='play',
            profile='play',solo_profile=True,preset=-1 if sp else 32,frames=frames,working_shaders=False))
    log=(folder/'game.log').read_text(errors='replace')
    assert '[ERROR' not in log
    if not probe_mode:assert '[Integration]' in log and '[Coverage]' in log
    assert ('Spatially grouped' in log) != sp
    data=json.loads((folder/'result.json').read_text())
    data['audit_mode']=mode
    if probe_mode and not mode.startswith('isla'):
        rows=[list(map(int,l.split('[PathAudit] ')[1].split())) for l in log.splitlines() if '[PathAudit] ' in l]
        assert len(rows)==frames-1
        pixels=(800*450 if mode=='sponzawidegi' else 640*480) if gi else 742*556
        for i,r in enumerate(rows):
            assert r[0]==i and r[1]==pixels
            if not gi:assert r[1]==r[2]+r[3]
        keys=ray_metrics if gi else metrics
        start=36 if gi else 20
        totals={k:sum(r[j+1] for r in rows[start:]) for j,k in enumerate(keys)}
        if gi:
            assert totals['segments']==sum(totals[k] for k in ['first','second','third','later'])
            assert totals['paths']==totals['first']==totals['hit0']+totals['firstSky']
        data['gi_counts' if gi else 'coverage']=totals
        data['counter_frames']=len(rows)-start
    data['scene']='sponza' if sp else 'isla-vista'
    (folder/'result.json').write_text(json.dumps(data,indent=2))
    return folder

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode',choices=['controlbuild','control','controlwind','build','sponzagi','sponzawidegi','sponzawidenosleep','sponzawideold','sponzawide','sponzawide3','sponza','sponza58','sponza3','isla58','isla','play'])
    p.add_argument('--frames',type=int,default=160)
    p.add_argument('--probe',action='store_true')
    a=p.parse_args()
    if a.probe and a.mode not in ('build','sponza58','sponza3','isla','isla58','play'):p.error('Use sponza58 for the counter comparison')
    if a.mode=='controlbuild':detail.build(work/'control',work/'control.exe',control,['app_entry','renderer_frame','vk_accel'])
    elif a.mode=='build':
        if a.probe:detail.build(work/'probe',work/'attribution.exe',attribution,['app_entry','renderer_frame','renderer','vk_context'])
        else:detail.build(work,exe,instrument,['app_entry','renderer_frame'])
    else:
        if a.frames<80:p.error("At least 80 frames required")
        run(a.mode,a.frames,a.probe)
