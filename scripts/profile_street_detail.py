"""Private Windows street timing experiment. Never installs a host or changes the scene."""
import argparse
import re
import shutil
import subprocess
from pathlib import Path

import studio_agent as agent
from studio_agent import BUILD, PUBLISH, reserve, root

work = root / 'out/street-detail'
exe = work / 'detail.exe'
prefix = """
#include "core/street_perf.hpp"
namespace detail_probe {
using namespace aether::street_perf;
inline auto tick(){return Clock::now();}
inline double ms(Clock::time_point t){return elapsed(t,tick());}
}
namespace dp=detail_probe;
"""


def instrument(source):
    code = source.read_text(encoding='utf-8-sig')

    def edit(old, new, count=1):
        nonlocal code
        if code.count(old) != count:
            raise ValueError(f'Check changed {source.name} at {old}')
        code = code.replace(old, new)

    def before(old, new, count=1):
        edit(old, new + '\n    ' + old, count)

    def after(old, new, count=1):
        edit(old, old + '\n    ' + new, count)

    if source.name == 'vk_context.cpp':
        edit('qpci.queryCount = 64;', 'qpci.queryCount = 68;')
    elif source.name == 'vk_accel.cpp':
        before('batch.masks.resize(mrView.size());', 'auto scanStart=dp::tick();')
        before('auto work=[&](Range& range)', 'dp::append("scan",dp::ms(scanStart)); auto fillStart=dp::tick();')
        before('for(const auto& range:ranges)', 'dp::append("fill",dp::ms(fillStart));')
        before('bool anyRefit = false;', '''
    double palmBytes=0,hairBytes=0,palmCopy=0,hairCopy=0;
    double copy=0,flush=0,encode=0,bytes=0,meshes=0,tris=0,reset=0;
    static int detailFrame=0;
    ++detailFrame;''')
        before('if (pending) vkCmdBuildAccelerationStructuresKHR', 'auto recordStart=dp::tick();')
        after('pending,builds.data(),pointers.data());', 'encode+=dp::ms(recordStart);')
        before('gm.currVbIdx ^= 1u;', 'meshes++; tris+=gm.indexCount/3;')
        before('std::memcpy(dstVB.mapped,', '''
        if(detailFrame==15) AETHER_INFO("Detail","%s vertices=%u triangles=%u",sceneMeshes[i].name.c_str(),gm.vertexCount,gm.indexCount/3);
        bytes+=vbSize;
        auto t=dp::tick();''')
        before('vmaFlushAllocation(ctx.allocator(), dstVB.allocation,', '''double cost=dp::ms(t); copy+=cost;
        if(sceneMeshes[i].name.find(" crown / ")!=std::string::npos){ palmBytes+=vbSize; palmCopy+=cost; }
        if(sceneMeshes[i].name.find("hs_transfer")!=std::string::npos){hairBytes+=vbSize; hairCopy+=cost;}
        t=dp::tick();''')
        before('if (sceneMeshes[i].resetPrevVb) {', 'flush+=dp::ms(t);')
        after('if (sceneMeshes[i].resetPrevVb) {', '++reset;')
        before('// 2. Collect TLAS instances', '''
    vkCmdWriteTimestamp2(cmd,VK_PIPELINE_STAGE_2_BOTTOM_OF_PIPE_BIT,ctx.timestampPool(),65);
    dp::append("palmBytes",palmBytes); dp::append("hairBytes",hairBytes);
    dp::append("palmCopy",palmCopy); dp::append("hairCopy",hairCopy);
    dp::append("copy",copy); dp::append("flush",flush); dp::append("encode",encode);
    dp::append("bytes",bytes); dp::append("meshes",meshes); dp::append("tris",tris); dp::append("reset",reset);''')
        before('const auto written=prepared->upload(m_instanceBuffer.mapped,', 'dp::append("slots",count); auto tlasStart=dp::tick();')
        after('m_instanceBuffer.allocation, 0, count * sizeof(VkAccelerationStructureInstanceKHR));',
              'dp::append("tlasCopy",dp::ms(tlasStart));')
    elif source.name == 'renderer_frame.cpp':
        def stamp(n):
            return f'vkCmdWriteTimestamp2(m_cmd,VK_PIPELINE_STAGE_2_BOTTOM_OF_PIPE_BIT,m_ctx.timestampPool(),{n});'
        after('m_renderGraph.resolveTimings(m_ctx);', '''
    static bool recordedDetail=false;
    uint64_t q[4]{};
    if(recordedDetail && vkGetQueryPoolResults(m_ctx.device(),m_ctx.timestampPool(),64,4,sizeof(q),q,sizeof(q[0]),VK_QUERY_RESULT_64_BIT)==VK_SUCCESS){
        double k=m_ctx.timestampPeriodNs()*1e-6;
        dp::append("gpuBLAS",k*(q[1]-q[0])); dp::append("gpuTLAS",k*(q[2]-q[1]));
        dp::append("gpuWhole",k*(q[3]-q[0]));
    }
    dp::append("index",m_frameIndex);''')
        before('m_accel.updateDynamicMeshesAndBuildTLAS(m_ctx, m_cmd, scene, instances,overlap',
               'vkCmdResetQueryPool(m_cmd,m_ctx.timestampPool(),64,4);\n    '+stamp(64))
        before('street_perf::split("instances");',stamp(66))
        after('m_dlssgInterp : m_outputLDR, imgIndex);', stamp(67)+' recordedDetail=true;')
        before('stepFrameWeatherSim(scene,camera,settings,totalTime,dt);','auto weatherStart=dp::tick();')
        after('stepFrameWeatherSim(scene,camera,settings,totalTime,dt);','dp::append("weather",dp::ms(weatherStart));')
        before('const bool alreadyUploaded = !growMetadata && overlap', 'auto metaStart=dp::tick();')
        before('updateSceneBuffers(scene, camera, settings, totalTime, dt);\n    updateSet0Bindings();\n\n    recordComputeGraph(m_cmd, camera, settings);\n\n    street_perf',
               'dp::append("meta",dp::ms(metaStart));')
    elif source.name == 'scene.cpp':
        before('for (Entity e : skinnedEntities) {','double skin=0,vertices=0,clothTime=0;')
        before('applyLinearBlendSkinning(\n            skeleton,','auto skinStart=dp::tick();')
        after('            palettePtr, activeShowcase()==ShowcaseSceneId::IslaVista && skeleton.externalPoseMode, shirt);', '''
        skin+=dp::ms(skinStart); vertices+=sk.bindPositions.size(); auto clothStart=dp::tick();''')
        before('        anyUpdated = true;\n    }\n\n    for (Entity e : animNodeEntities)', 'clothTime+=dp::ms(clothStart);')
        before('for (Entity e : animNodeEntities)', '''
    dp::append("skin",skin); dp::append("vertices",vertices); dp::append("shirt",clothTime);''')
    elif source.name == 'physics.cpp':
        before('const u64 bvhKey = useCache', 'auto hashStart=dp::tick();')
        after('const u64 bvhKey = useCache ? hashMeshBvhKey(mesh, nTris) : 0ull;',
              'double hashTime=dp::ms(hashStart);')
        before('m_meshBvhs[meshId]=std::move(tree);', '''
                if(dp::ms(hashStart)>1) AETHER_INFO("CollisionDetail","map %u %s %u tris hash %.3f total %.3f",meshId,mesh.name.c_str(),nTris,hashTime,dp::ms(hashStart));''')
        before('m_meshBvhs[meshId] = std::move(loaded);','''
                if(dp::ms(hashStart)>1) AETHER_INFO("CollisionDetail","disk %u %s %u tris hash %.3f total %.3f",meshId,mesh.name.c_str(),nTris,hashTime,dp::ms(hashStart));''')
        before('m_meshBvhs[meshId] = std::move(built);','''
    if(dp::ms(hashStart)>1) AETHER_INFO("CollisionDetail","build %u %s %u tris hash %.3f total %.3f",meshId,mesh.name.c_str(),nTris,hashTime,dp::ms(hashStart));''')
        before('snapshotPrevTransforms(scene);','auto prevStart=dp::tick();')
        after('snapshotPrevTransforms(scene);','dp::append("snapshot",dp::ms(prevStart)); double rigid=0,cloth=0;')
        before('stepRigidBodies(scene, FIXED_DT);','auto t=dp::tick();')
        after('stepRigidBodies(scene, FIXED_DT);','rigid+=dp::ms(t); t=dp::tick();')
        after('stepCloth(scene, FIXED_DT, totalTime);','cloth+=dp::ms(t);')
        before('// Recompute normals on dynamic cloth meshes once per frame','''
    dp::append("rigid",rigid);dp::append("cloth",cloth);dp::append("steps",substeps);
    dp::append("bodies",scene.registry().view<RigidBody>().size());''')
    elif source.name == 'character_controller.cpp':
        before('updateActionProps(scene, physics, safeDt);','auto propsStart=dp::tick();')
        after('updateActionProps(scene, physics, safeDt);','dp::append("props",dp::ms(propsStart));auto camStart=dp::tick();')
        after('if (updateCam) {\n        updateCameraRig(scene, physics, camera, safeDt);\n    }','dp::append("camera",dp::ms(camStart));')
        before('m_secondary.stepHairXPBD(scene, skel, charRootM, m_colDebug.rig, safeDt);','auto hairStart=dp::tick();')
        after('m_secondary.stepHairXPBD(scene, skel, charRootM, m_colDebug.rig, safeDt);','dp::append("hair",dp::ms(hairStart));')
    elif source.name == 'active_ragdoll_bridge.cpp':
        before('cybr::motion::StaticRaycastFn rayFn =','double rays=0,rayMs=0; auto sessionStart=dp::tick();',2)
        before('PhysicsRayHit h = physics.raycast(scene, origin, dir, maxDist, true);','auto t=dp::tick();',2)
        after('PhysicsRayHit h = physics.raycast(scene, origin, dir, maxDist, true);','++rays; rayMs+=dp::ms(t);',2)
        after('m_session.lastError().c_str());\n        return false;\n    }\n\n    const std::size_t n = std::min(skel.joints.size(), m_poseScratch.joints.size());',
              'dp::append("motion",dp::ms(sessionStart));dp::append("rayMs",rayMs);dp::append("rays",rays);')
    else:
        raise ValueError(source)
    return prefix + code


def build(work=work, exe=exe, transform=instrument, sources=None):
    # The published objects form the baseline. Only recompile instrumented copies,
    # inside the publisher lock, and never write the shared executable.
    work.mkdir(parents=True, exist_ok=True)
    with reserve(BUILD, [PUBLISH], label='street timing build', cpu_only=True):
        graph = (BUILD/'build.ninja').read_text()
        def rule(target):
            match = re.search(r'^build '+re.escape(target)+r': \S+ ([^\n]+)\n((?:  .*\n)+)',graph,re.M)
            inputs = match[1].split(' |')[0].split()
            return inputs,dict(re.findall(r'^  (\w+) = (.*)$',match[2],re.M))
        objects,link = rule('cybrvybe_studio.exe')
        batch = [r'@call C:\VSBuildTools\Common7\Tools\VsDevCmd.bat -arch=x64 -host_arch=x64 >nul || exit /b 1']
        for name in sources or ['vk_context','renderer_frame','vk_accel','scene','physics','active_ragdoll_bridge','character_controller']:
            obj, = [o for o in objects if Path(o).name == name+'.cpp.obj']
            paths,flags = rule(obj)
            src = Path(paths[0].replace('$:',':'))
            cpp = work/src.name
            generated=transform(src)
            if not cpp.exists() or cpp.read_text(encoding='utf-8')!=generated:
                cpp.write_text(generated,encoding='utf-8')
            output = work/(name+'.obj')
            objects[objects.index(obj)]=str(output)
            if output.exists() and output.stat().st_mtime>max(cpp.stat().st_mtime,(BUILD/obj).stat().st_mtime):
                continue
            batch.append(f'cl /nologo /c {flags["DEFINES"]} {flags["INCLUDES"]} {flags["FLAGS"]} '
                         f'/I"{src.parent}" /Fo"{output}" /Fd"{work}/detail.pdb" "{cpp}" || exit /b 1')
        rsp = work/'link.rsp'
        rsp.write_text('\n'.join(f'"{o}"' for o in objects)+'\n'+link['LINK_FLAGS']+' '+link['LINK_LIBRARIES'])
        batch.append(f'link /nologo /out:"{exe}" @"{rsp}" || exit /b 1')
        script = work/'build.cmd'
        script.write_text('\n'.join(batch)+'\n')
        subprocess.run(['cmd','/c',str(script)],cwd=BUILD,check=True)


def gi_probe(folder):
    # Only the temporary GI raygen source changes. Adjacent frames use different
    # break points inside one compiled shader. Leave 36 frames for warmup.
    path=folder/'shaders/pathtrace_gi.rgen'
    body=(path.parent/'pathtrace_gi_body.glsl').read_text()
    diffuse=(path.parent/'subpath_diffuse.glsl').read_text()
    def patch(s,key,value):
        if s.count(key)!=1:
            raise ValueError(key)
        return s.replace(key,value)
    diffuse = '''
uint probeMode() {
    uint i=uSettings.frameIndex;
    if (i<36u || i>=180u) return 0u;
    return ((i-36u)*5u+((i-36u)/9u)*2u)%9u;
}
''' + diffuse
    diffuse=patch(diffuse,'bool forceOpaque = (diffuseCount >= 2u);','''
        if(probeMode()==1u) break;
        bool forceOpaque = (diffuseCount >= 2u);''')
    diffuse=patch(diffuse,'if (diffuseCount == 0u && !fastSecondRay && uSettings.particleEmitterCount','''
        if(probeMode()==2u){
            outLo=hit.hit ? abs(hit.geomN)*.001 : vec3(.001);
            break;
        }
        if (diffuseCount == 0u && !fastSecondRay && uSettings.particleEmitterCount''')
    diffuse=patch(diffuse,'if (diffuseCount >= maxDiffuse) break;',
        'if (diffuseCount >= maxDiffuse || probeMode()==3u || (probeMode()==8u && diffuseCount>=1u)) break;')
    diffuse=patch(diffuse,'if (evalSun) {','if (evalSun && probeMode()!=4u) {')
    body=patch(body,'#include "subpath_diffuse.glsl"',diffuse)
    body=patch(body,'if (leaf) nGiRays = max(nGiRays,2);','''
        if (leaf) nGiRays = max(nGiRays,2);
        if (probeMode()==5u || (probeMode()==6u && coastalShade && surfN.y<.62)
            || (probeMode()==7u && leaf)) nGiRays=1;''')
    path.write_text(patch(path.read_text(),'#include "pathtrace_gi_body.glsl"',body))

def run(repeats,probe=False,frames=180):
    cache = agent.private_pipeline_cache
    if probe:
        def read_only(build,folder,*,save=False):
            if not save:
                return cache(build,folder)
        agent.private_pipeline_cache=read_only
    original = agent.snapshot
    def snapshot(folder,working):
        host = original(folder,working)
        shutil.copy2(exe,host)
        if probe:
            gi_probe(folder)
        return host
    agent.snapshot = snapshot
    try:
        for _ in range(repeats):
            agent.run(argparse.Namespace(name='streetGI' if probe else 'streetDetail',walk=not probe,avatar=True,profile='play',
                solo_profile=True,frames=192 if probe else frames,preset=32,working_shaders=False))
    finally:
        agent.snapshot = original
        agent.private_pipeline_cache=cache


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build',action='store_true')
    parser.add_argument('--run',type=int,default=0)
    parser.add_argument('--gi',action='store_true',help='Private ablation only, never count as FPS')
    parser.add_argument('--frames',type=int,default=180,help='Walk length including 20 warmup frames')
    opts=parser.parse_args()
    if not opts.gi and opts.frames<=20:
        parser.error('The walk needs at least one frame after warmup')
    if opts.build:
        build()
    if opts.run:
        run(opts.run,opts.gi,opts.frames)
