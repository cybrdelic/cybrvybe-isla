"""Private Isla Vista Vulkan diagnostics. Does not publish or change live shaders."""
import argparse
import os
from pathlib import Path
import shutil
from unittest.mock import patch

import profile_street_detail as detail
import studio_agent as agent

work = agent.root/'out/gi-audit'
exe = work/'audit.exe'

def one(s, anchor, replacement):
    if s.count(anchor) != 1:
        raise ValueError(f'Audit anchor changed ({s.count(anchor)}): {anchor}')
    return s.replace(anchor, replacement)


def host(source):
    s = source.read_text(encoding='utf-8-sig')
    if source.name == 'vk_context.cpp':
        s=one(s,'    // Feature chain','''
    VkPhysicalDevicePipelineExecutablePropertiesFeaturesKHR pe{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_PIPELINE_EXECUTABLE_PROPERTIES_FEATURES_KHR};
    if (std::getenv("IV_COMPILER_INFO")) {
        if(!hasChosenDevExt(VK_KHR_PIPELINE_EXECUTABLE_PROPERTIES_EXTENSION_NAME)) std::abort();
        VkPhysicalDeviceFeatures2 avail{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_FEATURES_2};
        avail.pNext=&pe;
        vkGetPhysicalDeviceFeatures2(m_physicalDevice,&avail);
        if(!pe.pipelineExecutableInfo) std::abort();
        deviceExts.push_back(VK_KHR_PIPELINE_EXECUTABLE_PROPERTIES_EXTENSION_NAME);
    }
    // Feature chain''')
        anchor='void** tail = &rayQueryFeat.pNext;'
        return one(s,anchor,anchor+'\n        if(pe.pipelineExecutableInfo){ *tail=&pe; tail=&pe.pNext; }')
    if source.name=='renderer.cpp':
        s=one(s,'namespace aether {','''namespace aether {
GpuBuffer auditReadback{};
static void auditStats(VkDevice dev, VkPipeline pipe, const char* file) {
    VkPipelineInfoKHR pi{VK_STRUCTURE_TYPE_PIPELINE_INFO_KHR};
    pi.pipeline=pipe;
    uint32_t n=0;
    AETHER_CHECK_VK(vkGetPipelineExecutablePropertiesKHR(dev,&pi,&n,nullptr));
    AETHER_INFO("Audit", "%s executables %u",file,n);
    std::vector<VkPipelineExecutablePropertiesKHR> props(n);
    for(auto& p:props) p.sType=VK_STRUCTURE_TYPE_PIPELINE_EXECUTABLE_PROPERTIES_KHR;
    if(n) AETHER_CHECK_VK(vkGetPipelineExecutablePropertiesKHR(dev,&pi,&n,props.data()));
    for(uint32_t i=0;i<n;i++){
        VkPipelineExecutableInfoKHR ei{VK_STRUCTURE_TYPE_PIPELINE_EXECUTABLE_INFO_KHR};
        ei.pipeline=pipe; ei.executableIndex=i;
        uint32_t m=0;
        AETHER_CHECK_VK(vkGetPipelineExecutableStatisticsKHR(dev,&ei,&m,nullptr));
        AETHER_INFO("Audit","%s %u %s subgroup %u stats %u",file,i,props[i].name,props[i].subgroupSize,m);
        std::vector<VkPipelineExecutableStatisticKHR> stats(m);
        for(auto& t:stats) t.sType=VK_STRUCTURE_TYPE_PIPELINE_EXECUTABLE_STATISTIC_KHR;
        if(m) AETHER_CHECK_VK(vkGetPipelineExecutableStatisticsKHR(dev,&ei,&m,stats.data()));
        for(auto& t:stats){
            auto v=t.value;
            double num=t.format==VK_PIPELINE_EXECUTABLE_STATISTIC_FORMAT_FLOAT64_KHR ? v.f64 :
                t.format==VK_PIPELINE_EXECUTABLE_STATISTIC_FORMAT_INT64_KHR ? double(v.i64) :
                t.format==VK_PIPELINE_EXECUTABLE_STATISTIC_FORMAT_BOOL32_KHR ? double(v.b32) : double(v.u64);
            AETHER_INFO("Audit","%s %u %s = %.4f (%s)",file,i,t.name,num,t.description);
        }
    }
}''')
        s=one(s,'rtpci.stageCount = 1;', '''if(std::getenv("IV_COMPILER_INFO")) rtpci.flags |= VK_PIPELINE_CREATE_CAPTURE_STATISTICS_BIT_KHR;
                rtpci.stageCount = 1;''')
        s=one(s,'const u32 hSize = m_ctx.rtShaderGroupHandleSize();','''if(std::getenv("IV_COMPILER_INFO")) auditStats(m_ctx.device(),jb.newPipe,jb.file);
                const u32 hSize = m_ctx.rtShaderGroupHandleSize();''')
        s=one(s,'''m_radianceCacheSSBO = createBuffer(m_ctx, RADIANCE_CACHE_SIZE * sizeof(RadianceCacheCellGPU),
        VK_BUFFER_USAGE_STORAGE_BUFFER_BIT | VK_BUFFER_USAGE_TRANSFER_DST_BIT,''','''auditReadback = createBuffer(m_ctx,128*sizeof(RadianceCacheCellGPU), VK_BUFFER_USAGE_TRANSFER_DST_BIT,VMA_MEMORY_USAGE_AUTO,true);
    m_radianceCacheSSBO = createBuffer(m_ctx, (RADIANCE_CACHE_SIZE+128) * sizeof(RadianceCacheCellGPU),
        VK_BUFFER_USAGE_STORAGE_BUFFER_BIT | VK_BUFFER_USAGE_TRANSFER_SRC_BIT | VK_BUFFER_USAGE_TRANSFER_DST_BIT,''')
        return one(s,'destroyBuffer(m_ctx, m_radianceCacheSSBO);','destroyBuffer(m_ctx,auditReadback);\n    destroyBuffer(m_ctx, m_radianceCacheSSBO);')
    assert source.name=='renderer_frame.cpp'
    s=one(s,'namespace aether {','namespace aether { extern GpuBuffer auditReadback;')
    anchor='m_renderGraph.resolveTimings(m_ctx);'
    s=one(s,anchor,anchor+'''

    static int lastAudit=-1;
    if(lastAudit>=0){
        vmaInvalidateAllocation(m_ctx.allocator(),auditReadback.allocation,0,VK_WHOLE_SIZE);
        auto* counters=static_cast<const RadianceCacheCellGPU*>(auditReadback.mapped);
        std::string row=std::to_string(lastAudit);
        for(int i=0;i<128;i++) row+=" "+std::to_string(counters[i].sampleCount);
        AETHER_INFO("PathAudit","%s",row.c_str());
        lastAudit=-1;
    }''')
    return one(s,'    recordComputeGraph(m_cmd, camera, settings);\n\n    street_perf::split("record");','''
    constexpr VkDeviceSize off=RADIANCE_CACHE_SIZE*sizeof(RadianceCacheCellGPU), len=128*sizeof(RadianceCacheCellGPU);
    auto auditSync=[&](VkPipelineStageFlags a,VkAccessFlags b,VkPipelineStageFlags c,VkAccessFlags d){
        VkMemoryBarrier mb{VK_STRUCTURE_TYPE_MEMORY_BARRIER};
        mb.srcAccessMask=b; mb.dstAccessMask=d;
        vkCmdPipelineBarrier(m_cmd,a,c,0,1,&mb,0,nullptr,0,nullptr);
    };
    vkCmdFillBuffer(m_cmd,m_radianceCacheSSBO.buffer,off,len,0);
    auditSync(VK_PIPELINE_STAGE_TRANSFER_BIT,VK_ACCESS_TRANSFER_WRITE_BIT,VK_PIPELINE_STAGE_ALL_COMMANDS_BIT,VK_ACCESS_MEMORY_READ_BIT|VK_ACCESS_MEMORY_WRITE_BIT);
    recordComputeGraph(m_cmd, camera, settings);
    auditSync(VK_PIPELINE_STAGE_ALL_COMMANDS_BIT,VK_ACCESS_MEMORY_WRITE_BIT,VK_PIPELINE_STAGE_TRANSFER_BIT,VK_ACCESS_TRANSFER_READ_BIT);
    VkBufferCopy auditRegion{off,0,len};
    vkCmdCopyBuffer(m_cmd,m_radianceCacheSSBO.buffer,auditReadback.buffer,1,&auditRegion);
    auditSync(VK_PIPELINE_STAGE_TRANSFER_BIT,VK_ACCESS_TRANSFER_WRITE_BIT,VK_PIPELINE_STAGE_HOST_BIT,VK_ACCESS_HOST_READ_BIT);
    lastAudit=int(m_frameIndex);
    street_perf::split("record");''')


def run(args):
    original=agent.snapshot
    cache=agent.private_pipeline_cache
    def private_cache(build,folder,*,save=False):
        if not save:
            return cache(build,folder)
    def snap(folder,working):
        target=original(folder,working)
        if args.mode in ('stats','count'):
            shutil.copy2(exe,target)
        if args.mode!='stats':
            instrument(folder/'shaders',args.mode)
        return target
    if args.mode=='stats':
        os.environ['IV_COMPILER_INFO']='1'
    else:
        os.environ.pop('IV_COMPILER_INFO',None)
    with patch.object(agent,'snapshot',snap), patch.object(agent,'private_pipeline_cache',private_cache):
        result=agent.run(argparse.Namespace(name='pathAudit'+args.mode+('Walk' if args.walk else 'Fixed'),
            walk=args.walk,avatar=True,profile='play',solo_profile=True,frames=args.frames,
            preset=32,working_shaders=False))
    report(result,args.mode)
    return result



# Per-frame counters occupy extra cells beyond the original 262144 buckets.
# Keep indices uniform. Wave counts use subgroup election on the active lanes.
metrics = """
pixels surfaces paths split2 leaf2 coast2 ordinary2
segments first second third later sky firstSky hit0
lookup primaryQuery screenQuery deepQuery use primaryUse screenUse deepUse
strong parentUse weakUse tagConflict empty weak primaryMiss
claim claimOK record shade shaded0 sun shadow shadowCandidate indirectCandidate
exitNear exitDeep screenWork screenRecord screenUnclaimed splitSegments leafSegments
disabled0 ineligible0 excluded0 near0 fast0 other0
wavePath waveSegment waveShade waveLookup waveSun waveFirst waveSecond waveLater
splitSky splitShaded splitDeep leafDeep recordDeep shadowOpaque limit indirectOpaque
coastSurface leafSurface splitSurface baseRecorder primaryWouldContinue deepWouldContinue
shadowLimit indirectLimit firstQ directWarm fullWave waveEntry fullSegment
""".split()
assert len(metrics)==len(set(metrics)) and len(metrics)<=128


def instrument(folder,mode):
    if mode=='normal':
        return
    raygen=folder/'pathtrace_gi.rgen'
    body=(folder/'pathtrace_gi_body.glsl').read_text()
    diff=(folder/'subpath_diffuse.glsl').read_text()
    rt=(folder/'rt_shared.glsl').read_text()
    def at(s,key,extra):
        return one(s,key,extra+'\n'+key)
    def after(s,key,extra):
        return one(s,key,key+'\n'+extra)
    if mode=='cost':
        # Interleaved private diagnostic. Hold both samples, test their routing.
        # First 36 frames and the final capture return to the original path.
        body=at(body,'void main() {',"""
uint auditRoute(){
    uint i=uSettings.frameIndex;
    if(i<36u || i>=196u) return 0u;
    uint t=i-36u;
    return ((t%4u) ^ ((t/4u)%4u));
}""")
        current='bool fullMiss = splitShade && gi == 1;' in body
        key='if (coastalShade && gi == 1 && !splitShade) rayCacheQuery = false;' if current else 'if(coastalShade && gi==1) rayCacheQuery=false;'
        body=one(body,key,
                 'if(coastalShade && gi==1 && (!splitShade || auditRoute()!=2u)) rayCacheQuery=false;')
        key='useRadCache, rayCacheQuery,' if current else 'useRadCache && !(splitShade && gi==1), rayCacheQuery,'
        body=one(body,key,'useRadCache && !(splitShade && gi==1 && (auditRoute()==0u || auditRoute()==3u)), rayCacheQuery,')
        body=at(body,'bool fastSecondRay =', 'if(auditRoute()==3u && splitShade && gi==1) continue;')
    elif mode=='count':
        raygen.write_text(at(raygen.read_text(),'#include "pathtrace_gi_body.glsl"',"""
#extension GL_KHR_shader_subgroup_basic : require
#extension GL_KHR_shader_subgroup_ballot : require
"""))
        def count(*items):
            result=[]
            for item in items:
                name,_,test=item.partition(':')
                slot=metrics.index(name)
                if name.startswith('wave'):
                    result.append(f'auditWave({slot}u);')
                else:
                    result.append(f'auditCount({slot}u,{test or "true"});')
            return '\n'.join(result)
        pre="""
bool auditSplit=false, auditLeaf=false;
void auditCount(uint slot, bool test) {
    uint n=subgroupBallotBitCount(subgroupBallot(test));
    if(subgroupElect() && n>0u) atomicAdd(radCache[RADIANCE_CACHE_SIZE+slot].sampleCount,n);
}
void auditWave(uint slot) {
    if(subgroupElect()) atomicAdd(radCache[RADIANCE_CACHE_SIZE+slot].sampleCount,1u);
}
"""
        body=after(body,'#include "common.glsl"',pre)
        body=at(body,'bool cacheCold =',count('pixels','waveEntry','fullWave:subgroupBallotBitCount(subgroupBallot(true))==32u'))
        body=after(body,'bool baseCacheQuery = useRadCache && !cacheCold && !isPrewarmPass && ((tileHash & qMask) != 0u);',count('baseRecorder:!baseCacheQuery'))
        body=at(body,'vec2 baseGiXi =',count('surfaces','coastSurface:coastalShade','leafSurface:leaf','splitSurface:splitShade','directWarm:earlyWarm'))
        body=at(body,'traceDiffuseSubpath(giStartPos,',"""
                auditSplit=splitShade && gi==1;
                auditLeaf=leaf && gi==1;
        """+count('paths','wavePath','split2:auditSplit','leaf2:auditLeaf','coast2:coastalShade && gi==1',
                  'ordinary2:gi>0 && !auditSplit && !auditLeaf','firstQ:rayCacheQuery'))
        # Split RT helpers out locally so the specular and G-buffer modules stay unchanged.
        rt=after(rt,'rayQueryInitializeEXT(rq, uTLAS, rFlags, cullMask, origin, tMin, dir, tMax);',
                 count('indirectOpaque:forceOpaque'))
        rt=at(rt,'if (passesCandidateHit(ci, pi, cb, false, true, 0.0, zeroRng))',count('indirectCandidate'))
        def scoped(start,end,fn):
            nonlocal rt
            lo=rt.index(start)
            hi=rt.index(end,lo)
            rt=rt[:lo]+fn(rt[lo:hi])+rt[hi:]
        scoped('HitSurface traceRayQueryIndirect','bool traceShadowOpaque(',lambda s:
               one(s,'if (++rqIter >= 128u) break;', 'if (++rqIter >= 128u) {'+count('indirectLimit')+'break;}'))
        scoped('bool traceShadowOpaque(','bool traceShadow(',lambda s: at(s,'rayQueryInitializeEXT(',count('shadow','shadowOpaque')))
        scoped('bool traceShadow(','vec3 traceShadowTransmittance(',lambda s:
               one(at(at(s,'rayQueryInitializeEXT(',count('shadow')),'if (passesCandidateHit(',count('shadowCandidate')),
                   'if (++rqIter >= 128u) break;','if (++rqIter >= 128u){'+count('shadowLimit')+'break;}'))
        body=one(body,'#include "rt_shared.glsl"',rt)
        diff=at(diff,'bool forceOpaque = (diffuseCount >= 2u);',count(
            'segments','waveSegment','first:diffuseCount==0u','second:diffuseCount==1u','third:diffuseCount==2u','later:diffuseCount>2u',
            'splitSegments:auditSplit','leafSegments:auditLeaf','recordDeep:recordCacheSample',
            'fullSegment:subgroupBallotBitCount(subgroupBallot(true))==32u')+"""
            if(diffuseCount==0u){"""+count('waveFirst')+"""}
            else if(diffuseCount==1u){"""+count('waveSecond')+"""}
            else{"""+count('waveLater')+"""}""")
        diff=at(diff,'if (diffuseCount == 0u && hit.hit)',count('hit0:diffuseCount==0u && hit.hit','sky:!hit.hit',
            'firstSky:diffuseCount==0u && !hit.hit','splitSky:auditSplit && !hit.hit',
            'splitDeep:auditSplit && diffuseCount>0u','leafDeep:auditLeaf && diffuseCount>0u'))
        diff=at(diff,'if (useRadCache && isOpaqueCacheable)',count(
            'disabled0:diffuseCount==0u && !useRadCache','ineligible0:diffuseCount==0u && useRadCache && !isOpaqueCacheable'))
        diff=at(diff,'if (queryPrimary || screenStabRecorder || queryDeep)',"""
            if(diffuseCount==0u && !queryPrimary && !screenStabRecorder && !queryDeep){
                """+count('excluded0:matFlags>0.15','near0:matFlags<=0.15 && hit.t<minCacheHitT',
                          'fast0:matFlags<=0.15 && hit.t>=minCacheHitT && fastSecondRay',
                          'other0:matFlags<=0.15 && hit.t>=minCacheHitT && !fastSecondRay')+'}')
        diff=after(diff,'if (queryPrimary || screenStabRecorder || queryDeep) {',
                   count('lookup','waveLookup','primaryQuery:queryPrimary','screenQuery:screenStabRecorder','deepQuery:queryDeep'))
        diff=at(diff,'if (gotIrr) {',count('strong:fineW>=0.045','parentUse:gotIrr && fineW<0.045 && usedParent',
            'weakUse:gotIrr && fineW<0.045 && !usedParent','empty:!gotIrr && radCache[queryIdx].keyTag==0u',
            'tagConflict:!gotIrr && radCache[queryIdx].keyTag!=0u && radCache[queryIdx].keyTag!=queryTag',
            'weak:!gotIrr && radCache[queryIdx].keyTag==queryTag','primaryMiss:queryPrimary && !gotIrr'))
        diff=at(diff,'bool gotIrr =','bool usedParent=false;')
        diff=diff.replace('                        gotIrr = true;', '                        usedParent=true; gotIrr = true;')
        diff=after(diff,'if (gotIrr) {',count('use','primaryUse:queryPrimary','screenUse:screenStabRecorder','deepUse:queryDeep',
            'exitNear:queryPrimary','exitDeep:queryDeep','primaryWouldContinue:queryPrimary && diffuseCount<maxDiffuse',
            'deepWouldContinue:queryDeep && diffuseCount<maxDiffuse'))
        diff=at(diff,'if (existingTag == 0u || existingTag == cellTag)',count('claim','claimOK:existingTag==0u || existingTag==cellTag'))
        diff=at(diff,'vec3 offsetPos = hit.pos + hit.geomN * 0.0018;',count(
            'shade','waveShade','shaded0:diffuseCount==0u','splitShaded:auditSplit',
            'screenWork:diffuseCount==0u && all(equal(throughput,vec3(0)))',
            'screenRecord:diffuseCount==0u && all(equal(throughput,vec3(0))) && recordCacheSample',
            'screenUnclaimed:diffuseCount==0u && all(equal(throughput,vec3(0))) && !recordCacheSample'))
        diff=after(diff,'if (evalSun) {',count('sun','waveSun'))
        diff=at(diff,'if (diffuseCount >= maxDiffuse) break;',count('limit:diffuseCount>=maxDiffuse'))
        diff=after(diff,'if (recordCacheSample && isFiniteVec3(suffixRadiance)) {',count('record'))
    body=one(body,'#include "subpath_diffuse.glsl"',diff)
    raygen.write_text(one(raygen.read_text(),'#include "pathtrace_gi_body.glsl"',body))



def summary(rows):
    """Aggregate counts before division so a nearly empty frame has no extra weight."""
    from collections import Counter
    x=Counter()
    for r in rows:
        assert r['pixels']==742*556 and r['paths']>0
        assert r['segments']==r['first']+r['second']+r['third']+r['later']
        assert r['paths']==r['first']==r['firstSky']+r['hit0']
        assert r['lookup']==r['primaryQuery']+r['screenQuery']+r['deepQuery']
        assert r['use']==r['primaryUse']+r['screenUse']+r['deepUse']
        assert r['use']==r['strong']+r['parentUse']+r['weakUse']
        assert r['primaryMiss']+r['primaryUse']==r['primaryQuery']
        assert r['screenRecord']+r['screenUnclaimed']==r['screenWork']
        assert r['splitSegments']==r['splitDeep']+r['split2']
        assert r['record']<=r['claimOK']<=r['claim']
        assert r['exitNear']+r['exitDeep']==r['use']-r['screenUse']
        assert r['segments']<=32*r['waveSegment']
        x.update(r)
    assert rows
    def fraction(n,d):
        return round(n/d,5) if d else None
    def pct(a,b):
        return fraction(x[a]*100,x[b])
    return dict(frames=len(rows),totals=dict(x),
        percent=dict(allHit=pct('use','lookup'),primaryHit=pct('primaryUse','primaryQuery'),
                     recorderHit=pct('screenUse','screenQuery'),deepHit=pct('deepUse','deepQuery'),
                     primaryExitPerPath=pct('primaryUse','paths'),
                     endedByCache=fraction(100*(x['exitNear']+x['exitDeep']),x['paths']),
                     blockedClaim=fraction(100*(x['claim']-x['claimOK']),x['claim']),
                     splitSecondPaths=pct('split2','paths'),splitSegments=pct('splitSegments','segments'),
                     leafSecondPaths=pct('leaf2','paths'),leafSegments=pct('leafSegments','segments'),
                     continueOnce=pct('second','paths'),continueTwice=pct('third','paths'),
                     disabledOnHit=pct('disabled0','hit0'),shortOnHit=pct('near0','hit0'),
                     excludedOnHit=pct('excluded0','hit0')),
        lanes={key:fraction(x[a],x[b]) for key,a,b in [
            ('entry','pixels','waveEntry'),('path','paths','wavePath'),('first','first','waveFirst'),
            ('second','second','waveSecond'),('shade','shade','waveShade'),('lookup','lookup','waveLookup'),
            ('sun','sun','waveSun')]} |
            {'later':fraction(x['third']+x['later'],x['waveLater'])},
        per_frame=dict(segments=fraction(x['segments'],len(rows)),
            exitsBeforeDepthLimit=fraction(x['primaryWouldContinue']+x['deepWouldContinue'],len(rows)),
            continuedForCache=fraction(x['screenRecord'],len(rows)),
            continuedNoDestination=fraction(x['screenUnclaimed'],len(rows)),
            raysPerPath=fraction(x['segments'],x['paths'])))


def route_table(lines):
    import re
    from statistics import median
    by_mode=[[] for _ in range(4)]
    # GPU timestamps in row i+1 are for submission i.
    for i in range(36,196):
        t=i-36
        mode=(t%4)^((t//4)%4)
        match=re.findall(r'\bPathTrace_GI_RT=([0-9.]+)',lines[i+1])
        assert len(match)==1
        by_mode[mode].append(float(match[0]))
    return {name:[median(g),median(g[:20]),median(g[20:])] for name,g in
            zip(['baseline','allowRecording','allowQueries','omitSplitSecond'],by_mode)}


def report(folder,mode):
    import json
    import re
    from compare_street_profiles import report as verify
    verify(folder)
    receipt=json.loads((folder/'result.json').read_text())
    iso=receipt['isolation']
    assert iso['closed_desktop'] and len(iso['renderer_pids'])==1 and iso['checks']>=2
    assert receipt['measurements']['generated_pairs']==0
    data=(folder/'game.log').read_text(errors='replace')
    assert '[ERROR' not in data and 'GI=1' in data and '742x556 -> 1280x960' in data
    output={'mode':mode,'host':receipt['host']}
    if mode=='stats':
        output['driver']=[s.split('[Audit] ')[-1] for s in data.splitlines() if '[Audit] ' in s]
        assert any('pathtrace_gi.rgen' in s for s in output['driver'])
    if mode=='count':
        rows=[]
        for line in data.splitlines():
            if '[PathAudit] ' not in line:
                continue
            i,*values=map(int,line.split('[PathAudit] ')[-1].split())
            assert len(values)==128 and i==len(rows)
            rows.append(dict(zip(metrics,values)))
        assert len(rows)==receipt['frames']-1
        output['steady']=summary(rows[36:])
        output['windows']=[summary(rows[i:i+40]) for i in range(36,len(rows),40)]
    if mode=='cost':
        output['GI_ms_median_then_halves']=route_table((folder/'profile.txt').read_text().splitlines())
    (folder/'gi-audit.json').write_text(json.dumps(output,indent=2))
    print(folder/'gi-audit.json')


def self_test():
    import tempfile
    from collections import Counter
    for mode in ('count','cost','normal'):
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp)
            for n in ['pathtrace_gi.rgen','pathtrace_gi_body.glsl','subpath_diffuse.glsl','rt_shared.glsl']:
                shutil.copy2(agent.BUILD/'shaders'/n,folder/n)
            instrument(folder,mode)
            body=(folder/'pathtrace_gi.rgen').read_text()
            assert ('auditCount(' in body)==(mode=='count')
            assert ('auditRoute(' in body)==(mode=='cost')
    frame=Counter(pixels=742*556,paths=4,first=4,hit0=3,firstSky=1,segments=6,second=2,
                  lookup=4,primaryQuery=2,primaryMiss=1,screenQuery=1,deepQuery=1,use=3,
                  primaryUse=1,screenUse=1,deepUse=1,exitNear=1,exitDeep=1,strong=1,parentUse=2,
                  waveSegment=2,screenWork=1,screenRecord=1,waveFirst=1,waveSecond=1)
    stats=summary([frame,frame])
    assert stats['percent']['allHit']==75 and stats['percent']['endedByCache']==50
    assert stats['lanes']['second']==2 and stats['per_frame']['raysPerPath']==1.5
    expected=[0,1,2,3,1,0,3,2,2,3,0,1,3,2,1,0]
    lines=['']*37+['PathTrace_GI_RT='+str(x+1) for x in expected*10]
    assert list(route_table(lines).values())==[[float(i)]*3 for i in range(1,5)]
    print('Shader anchors, synthetic counts, four-way delayed GPU attribution passed.')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode',choices=['build','stats','count','cost','normal','check','suite'])
    p.add_argument('--walk',action='store_true')
    p.add_argument('--frames',type=int,default=100)
    args=p.parse_args()
    if args.mode=='suite':
        self_test()
        detail.build(work,exe,host,['vk_context','renderer','renderer_frame'])
        for mode,walk,frames in [('count',False,120),('count',True,320),('cost',False,212),('stats',False,70)]:
            run(argparse.Namespace(mode=mode,walk=walk,frames=frames))
    elif args.mode=='check':
        self_test()
    elif args.mode=='build':
        detail.build(work,exe,host,['vk_context','renderer','renderer_frame'])
    else:
        if args.mode=='cost' and (args.frames<204 or args.walk):
            p.error('Cost probe needs at least 204 stationary frames')
        if args.frames<45:
            p.error('Need at least 45 frames for warmup and delayed counters')
        run(args)
