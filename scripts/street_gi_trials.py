"""Private shader trials for Isla Vista. Every run gets a fresh single-renderer lease."""
import argparse
from pathlib import Path
from unittest.mock import patch
import shutil
import json
import re

import audit_street_gi as audit
from audit_street_gi import one, agent
from compare_street_profiles import report


def tweak(folder,kind):
    path=folder/'pathtrace_gi_body.glsl'
    body=path.read_text()
    diff=(folder/'subpath_diffuse.glsl').read_text()
    if 'bool fullMiss = splitShade && gi == 1;' in body:
        # Undo just these two optimizations on the private copy. This also
        # keeps unrelated shader edits in both arms of future comparisons.
        start=body.index('// The two wall samples')
        body=body[:start]+'if(coastalShade && gi==1) rayCacheQuery=false;\n                '+body[body.index('traceDiffuseSubpath(',start):]
        body=one(body,'useRadCache, rayCacheQuery, fastSecondRay, fullMiss,',
                 'useRadCache && !(splitShade && gi==1), rayCacheQuery, fastSecondRay,')
        start=diff.index('// The coastal study has a high rate')
        diff=diff[:start]+diff[diff.index('void traceDiffuseSubpath(',start):]
        diff=one(diff,'bool fastSecondRay, bool fullMiss,','bool fastSecondRay,')
        diff=one(diff,'!coldCache && !fullMiss','!coldCache')
        for key in ['queryIdx','pIdx','pIdx2','backIdx']:
            diff=one(diff,'uint '+key+' = diffuseRadianceIndex(', 'uint '+key+' = hashRadianceCellLodWithTag(')
        for key,tag in [('cellIdx','cellTag'),('pCell','pTag'),('pCell3','pTag3')]:
            diff=one(diff,'claimDiffuseCell('+key+', '+tag+')','atomicCompSwap(radCache['+key+'].keyTag, 0u, '+tag+')')
    if kind=='regroup':
        # Isolate the cost of regrouping the surviving rays. Avoid any reorder
        # while the ray query object is live. Each block balances frame order.
        diff="""
uint reorderTest(){
    uint f=uSettings.frameIndex;
    if(f<36u || f>=196u) return 0u;
    uint t=f-36u;
    return (t%4u)^((t/4u)%4u);
}
"""+diff
        for key,snip in [
            ('vec3 V = -rd;', 'if(reorderTest()==1u) reorderThreadNV(hit.materialId & 15u,4u);'),
            ('vec3 offsetPos = hit.pos + hit.geomN * 0.0018;', '''if(reorderTest()==2u) reorderThreadNV(uint(recordCacheSample),1u);
        if(reorderTest()==3u && diffuseCount>0u) reorderThreadNV(0u,1u);''')]:
            diff=one(diff,key,'\n#ifdef AETHER_USE_NV_SER\n        '+snip+'\n#endif\n        '+key)
    if 'ser' in kind:
        anchor='vec3 offsetPos = hit.pos + hit.geomN * 0.0018;'
        diff=one(diff,anchor,'''#ifdef AETHER_USE_NV_SER
        if (uSettings.envMapParams.z < -1.5)
            reorderThreadNV(uint(recordCacheSample),1u);
#endif
        '''+anchor)
    if 'query' in kind:
        body=one(body,'if(coastalShade && gi==1) rayCacheQuery=false;',
                 'if(coastalShade && gi==1 && !splitShade) rayCacheQuery=false;')
        body=one(body,'useRadCache && !(splitShade && gi==1),','useRadCache,')
    if 'full' in kind:
        body=one(body,'rayCacheQuery, fastSecondRay,','rayCacheQuery, fastSecondRay, splitShade && gi==1,')
        diff=one(diff,'bool fastSecondRay, bool lastIndependentRay','bool fastSecondRay, bool fullMiss, bool lastIndependentRay')
        diff=one(diff,'useRadCache && isCacheQuery && !coldCache','useRadCache && isCacheQuery && !coldCache && !fullMiss')
    if 'alt' in kind:
        diff="""
// A secondary bucket stays in the same allocation. Look it up even when
// the original occupant has expired. Never overwrite another key.
uint altRadianceIndex(uint home, uint tag) {
    return (home ^ (tag & (RADIANCE_CACHE_SIZE - 1u)));
}
uint readRadIndex(uint home, uint tag) {
    if (radCache[home].keyTag == tag) return home;
    return altRadianceIndex(home,tag);
}
uint claimRadIndex(inout uint home, uint tag) {
    uint alternate = altRadianceIndex(home,tag);
    if (radCache[alternate].keyTag == tag) { home = alternate; return tag; }
    uint ex = atomicCompSwap(radCache[home].keyTag,0u,tag);
    if(ex==0u || ex==tag) return ex;
    home = alternate;
    return atomicCompSwap(radCache[home].keyTag,0u,tag);
}
"""+diff
        for key in ['queryIdx','pIdx','pIdx2','backIdx']:
            pattern=r'uint '+key+r' = (hashRadianceCellLodWithTag\([^\n]*, (\w+)\));'
            diff,n=re.subn(pattern,r'uint '+key+r' = readRadIndex(\1,\2);',diff)
            assert n==1
        for key,tag in [('cellIdx','cellTag'),('pCell','pTag'),('pCell3','pTag3')]:
            diff=one(diff,'atomicCompSwap(radCache['+key+'].keyTag, 0u, '+tag+')','claimRadIndex('+key+', '+tag+')')
    path.write_text(body)
    (folder/'subpath_diffuse.glsl').write_text(diff)


def run(args):
    original=agent.snapshot
    cache=agent.private_pipeline_cache
    def private_cache(build,folder,*,save=False):
        if not save:
            return cache(build,folder)
    def snap(folder,working):
        target=original(folder,working)
        if args.host:
            shutil.copy2(args.host,target)
        if args.count:
            shutil.copy2(audit.exe,target)
        if args.kind!='base':
            tweak(folder/'shaders',args.kind)
        if args.count:
            audit.instrument(folder/'shaders','count')
        return target
    name='giTrial'+args.kind+('Tile' if args.host else '')+('Count' if args.count else '')+('Walk' if args.walk else 'Fixed')
    with patch.object(agent,'snapshot',snap), patch.object(agent,'private_pipeline_cache',private_cache):
        result=agent.run(argparse.Namespace(name=name,walk=args.walk,avatar=True,profile='play',solo_profile=True,
            frames=args.frames,preset=32,working_shaders=False))
    if args.count:
        audit.report(result,'count')
    else:
        report(result)
    if args.kind=='regroup':
        data=audit.route_table((result/'profile.txt').read_text().splitlines())
        data=dict(zip(('original','material','shading','deepShading'),data.values()))
        print(data)
        (result/'modes.json').write_text(json.dumps(data,indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('kind',choices=['base','original','regroup','query','queryfull','queryalt','queryaltfull','queryaltfullser'])
    p.add_argument('--walk',action='store_true')
    p.add_argument('--count',action='store_true')
    p.add_argument('--host',type=Path)
    p.add_argument('--frames',type=int,default=212)
    args=p.parse_args()
    if args.kind=='regroup' and (args.frames<204 or args.walk or args.count):
        p.error('Reordering experiment requires 204+ stationary frames')
    if args.count and args.host:
        p.error('Counter and tile builds are separate')
    run(args)
