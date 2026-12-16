"""Report validated scene audit receipts. Takes explicit run directories."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import statistics as st
from PIL import Image
from report_street_detail import summary

base=Path(__file__).resolve().parents[1]
work=base/'out/integration-audit'
def extract(s):
    return {k:float(v) for k,v in re.findall(r'(\w+)=([0-9.e+-]+)(?= |$)',s)}
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def inventory():
    published=json.loads((base/'build-fast/published-studio.json').read_text())
    changed=[p for p,d in published['inputs'].items() if not (base/p).exists() or sha(base/p)!=d]
    staged=[p for p,d in published['inputs'].items() if p.startswith('shaders\\') and
            (not (base/'build-fast'/p).exists() or sha(base/'build-fast'/p)!=d)]
    assert not changed and not staged,(changed,staged)
    return {'published':published['installed'],'inputs':len(published['inputs']),'shaders':len([p for p in published['inputs'] if p.startswith('shaders\\')])}

def analyze(d):
    data=json.loads((d/'result.json').read_text())
    probe=d.name.startswith('coverage')
    assert sha(work/('control.exe' if d.name.startswith('integrationControl') else 'attribution.exe' if probe else 'inspect.exe'))==data['host']
    log=(d/'game.log').read_text(errors='replace')
    assert '[ERROR' not in log and 'Completed ' in log and 'Captured current view' in log
    assert data['isolation']['closed_desktop'] and len(data['isolation']['renderer_pids'])==1 and data['isolation']['checks']>=2
    assert not data['measurements']['generated_pairs']
    assert sha(d/'frame.png')==data['frame']
    with Image.open(d/'frame.png') as im:
        assert im.size==((1600,900) if 'Sponzawide' in d.name else (1280,960))
        im.thumbnail((896,672))
        im.convert('RGB').save(d/'review.jpg',quality=94)
    frames=(d/'profile.txt').read_text().splitlines()
    assert len(frames)==data['frames']
    times=[float(re.search(r' frame=([\d.]+)',s)[1]) for s in frames[data['measurements']['warmup']:]]
    assert abs(1000/st.mean(times)-data['measurements']['fps'])<=.0051
    obs=dict(id=d.name,pid=data['isolation']['renderer_pids'][0],fps=data['measurements']['fps'],p95=data['measurements']['frame_p95_ms'],
        fail=log.count('Failed to create DLSS-RR'),rr=re.findall(r'Created DLSS .*?feature \((.+)\)',log),
        accel=re.findall('TLAS summary: (.+)',log),camera=re.search('Captured current view at (.+)',log)[1])
    # Collect GPU medians independently, including every repeated bloom or filter pass.
    rows=[]
    for line in frames[data['measurements']['warmup']:]:
        from collections import Counter
        r=Counter()
        for token in line.split():
            k,v=token.split('=')
            if 'frame' in r:r['graph']+=float(v)
            r[k]+=float(v)
        rows.append(r)
    obs['times']=summary(rows)['min_median_p95_mean']
    if probe:
        obs['feature_ms']={str(attempt):[len(a),st.median(a)] for attempt in [0,1]
            if (a:=[r['feature'] for r in rows if r['attempt']==attempt])}
        if 'gi_counts' in data:obs['gi_counts']=data['gi_counts']
        if 'coverage' in data:
            c=data['coverage']
            assert c['pixels']==742*556*data['counter_frames'] and c['pixels']==c['sky']+c['surfaces']
            obs['counts']=c
            obs['per100surface']={k:round(v*100/c['surfaces'],4) for k,v in c.items()}
        return obs
    info=extract(re.search(r'\[Integration\] (.+)',log)[1])
    flags={n:int(i) for n,i in re.findall(r'const uint RF_(\w+)\s*=\s*1u << (\d+);',(base/'shaders/common.glsl').read_text())}
    obs['features']=[n for n,i in flags.items() if int(info['flags']) & (1<<i)]
    assert ('DLSS_RR' in obs['features'])==('NVIDIA_DLSS_RR' in rows[0])
    obs['settings']=info
    mats=[]
    for line in re.findall(r'\[Coverage\] (.+)',log):
        meta,name=line.split(' name=',1)
        mats.append({**extract(meta),'name':name})
    assert len(mats)==int(info['materials'])
    with (d/'materials.csv').open('w',encoding='utf-8',newline='') as out:
        w=csv.DictWriter(out,list(mats[0]))
        w.writeheader()
        w.writerows(mats)
    used=[m for m in mats if m['n']]
    def split(p):
        return [len(s:=[m for m in used if p(m)]),int(sum(m['tris'] for m in s))]
    obs['uses']={k:int(sum(m[k] for m in used)) for k in ['n','tris','alpha','omm','primary','secondary','shadow','dynamic']}
    obs['maps']={k:split(lambda m:m[k]>=0) for k in ['albedo','normals','mr','emissive']}
    obs['maps'].update({k:split(lambda m:m[k]>0) for k in ['proc','metal','coat','sheen','transmission','sss']})
    obs['maps'].update(total=split(lambda m:True),authored=split(lambda m:int(m['authored'])&1),
        leafClass=split(lambda m:m['flags'] in [.19,.25,.30,.38] and info['env']< -1.5),
        pbr=split(lambda m:min(m['albedo'],m['normals'],m['mr'])>=0),macro=split(lambda m:m['proc']==9))
    return obs

def analyze_maps(folder,material_csv,dest):
    from collections import defaultdict
    gltf=json.loads((folder/'block.gltf').read_text())
    with material_csv.open(encoding='utf-8') as f:
        used={r['name']:r for r in csv.DictReader(f) if int(float(r['authored']))&1 and float(r['n'])>0}
    sources={m['name']:m for m in gltf['materials']}
    assert len(sources)==len(gltf['materials'])
    assert not set(used)-set(sources)
    roles={'base':defaultdict(list),'normal':defaultdict(list),'rough':defaultdict(list)}
    for name in used:
        m=sources[name]
        p=m['pbrMetallicRoughness']
        for role,ref in zip(roles,[p['baseColorTexture'],m['normalTexture'],p['metallicRoughnessTexture']]):
            src=gltf['textures'][ref['index']]['source']
            roles[role][gltf['images'][src]['uri']].append(name)
    summary={}
    detail={}
    for role,srcs in roles.items():
        detail[role]={}
        for uri,names in srcs.items():
            with Image.open(folder/uri) as image:
                e=image.convert('RGB').getextrema()
                span=max(hi-lo for lo,hi in {'base':e,'normal':e[:2],'rough':e[1:2]}[role])
                detail[role][uri]=dict(names=names,size=image.size,range8=span)
        summary[role]=dict(maps=len(srcs),flat=sum(r['range8']==0 for r in detail[role].values()),
            flatMaterials=sum(len(r['names']) for r in detail[role].values() if not r['range8']),
            maxShared=max(map(len,srcs.values())),materials=sum(map(len,srcs.values())))
    dest.write_text(json.dumps(dict(summary=summary,detail=detail),indent=2))
    return summary

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('dir',type=Path,nargs='+')
    p.add_argument('--skip-map-scan',action='store_true')
    args=p.parse_args()
    work.mkdir(exist_ok=True,parents=True)
    host=inventory()
    results=[]
    for d in args.dir:
        o=analyze(d)
        (d/'integration.json').write_text(json.dumps(o,indent=2))
        if d.name.startswith('integrationIsla-') and not args.skip_map_scan:
            print(analyze_maps(base/'renders/6570/growth/assets/isla_vista',d/'materials.csv',work/'maps.json'))
        results.append(o)
        print(o['id'],o['fps'],o['fail'],o.get('feature_ms',''),round(o['times']['graph'][1],3))
    (work/'summary.json').write_text(json.dumps(dict(build=host,runs=results),indent=2))
