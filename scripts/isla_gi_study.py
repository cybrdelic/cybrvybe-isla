"""Compare work scheduling on private 70-frame Studio walk snapshots."""
import argparse
from pathlib import Path
from unittest.mock import patch
import studio_agent as agent

study = agent.root / 'out/agents/solar-range'
baseline = study / 'before'
snapshot = agent.snapshot
names = ('pathtrace_gi_body.glsl','subpath_diffuse.glsl','isla_marine.glsl','restir_di.comp')

def variant(folder,working):
    exe=snapshot(folder,args.variant=='working')
    for name in names:
        target = folder/'shaders'/name
        if args.variant=='working':
            continue
        # Do not silently label the current version as the original.
        source = study/'after' if 'grid' in args.variant else baseline
        code=(source/name).read_text()
        if 'sort' in args.variant and name=='pathtrace_gi_body.glsl':
            anchor='        float transThinP = isPrewarmPass'
            assert code.count(anchor)==1
            code=code.replace(anchor,'''        // Regroup rays before entering the divergent cache and path loops.
        // Keep seeds and stratum counts attached to the original pixel.
        if (uSettings.envMapParams.z < -1.5) {
            uint group = (leaf ? 4u : 0u) | (nGiRays > 1 ? 2u : 0u) | uint(isCacheQuery);
            AETHER_SER_REORDER(group, 3u);
        }
'''+anchor)
        if 'regroup' in args.variant and name=='subpath_diffuse.glsl':
            marker = '        bool forceOpaque = (diffuseCount >= 2u);'
            assert code.count(marker)==1
            code=code.replace(marker,'''#ifdef AETHER_USE_NV_SER
        // After cache hits and sky misses terminate, compact the surviving
        // paths before their next traversal. No ray or bounce is removed.
        if (diffuseCount > 0u && uSettings.envMapParams.z < -1.5) {
            uint hint = (uint(rd.y>0.) << 1u) | uint(recordCacheSample);
            reorderThreadNV(hint,2u);
        }
#endif
'''+marker)
        target.write_text(code)
    return exe

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('variant',choices=['base','sort','grid','sortgrid','regroupgrid','regroup','working'])
    p.add_argument('--frames',type=int,default=70)
    p.add_argument('--fixed',action='store_true')
    args=p.parse_args()
    prefix='gifixed-' if args.fixed else ('giperf-' if args.frames==70 else 'giload-')
    session=argparse.Namespace(name=prefix+args.variant,preset=32,frames=args.frames,profile='play',
        walk=not args.fixed,avatar=args.fixed,working_shaders=True)
    with patch.object(agent,'snapshot',variant):
        agent.run(session)
