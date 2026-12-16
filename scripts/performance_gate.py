"""Validate real presentations from isolated studio_agent Play profiles."""
import argparse, hashlib, json, math, re, statistics
from pathlib import Path

TARGET = dict(walk=110, drive=110, rain=100, crash=90, interior=100)

def read(folder):
    data = json.loads((folder/'result.json').read_text())
    log = (folder/'game.log').read_text(errors='replace')
    rows = (folder/'profile.txt').read_text().splitlines()
    m = data['measurements']
    def require(ok, msg):
        if not ok:
            raise ValueError(f'{folder.name} {msg}')
    require(data['profile']=='play' and data['isolation']['closed_desktop'], 'requires isolated Play')
    require(not data['frame_gen_requested'] and not m['generated_pairs'], 'generated frames')
    require('Completed ' in log and 'Navigation presented' not in log and
            'VK_ERROR_DEVICE_LOST' not in log and 'Saved PNG (1280x960)' in log,'capture incomplete')
    require(hashlib.sha256((folder/'frame.png').read_bytes()).hexdigest()==data['frame'],'capture hash')
    require(len(rows)==data['frames'] and m['warmup']>=20,'count or warmup')
    rows=rows[m['warmup']:]
    times=[float(re.search(r' frame=([\d.]+)',r)[1]) for r in rows]
    require(len(times)==m['frames'] and len(times)>=120 and min(times)>0,'insufficient real frames')
    fps=1000/statistics.mean(times)
    require(abs(fps-m['fps'])<.0051,'invalid fps')
    def get(pattern):
        hits=re.findall(pattern,log)
        require(bool(hits),pattern)
        return hits[-1]
    wet=sum('WaterWavePDE=' in r for r in rows)/len(rows)
    signature=(data['preset'],data['mode'],get(r'Initialized device: (.+?) \('),
        get(r'Present Mode: (\w+)'),get(r'Ray Reconstruction feature \((.+?)\)'),wet>.9)
    builds=int(get(r'TLAS summary: builds=(\d+)'))
    cold=int(get(r'normal creations (\d+)'))
    driving=sum("driveControl=" in row for row in rows)/len(rows)
    crash=[ms for row,ms in zip(rows,times) if " panelSolve=" in row]
    impact_fps=round(1000/statistics.mean(crash),2) if crash else None
    groups=[]
    for i,(row,ms) in enumerate(zip(rows,times)):
        if ' panelSolve=' not in row:continue
        if not i or ' panelSolve=' not in rows[i-1]:groups.append([])
        groups[-1].append(ms)
    windows=[dict(n=len(g),ms=sum(g),fps=round(1000/statistics.mean(g),2),worst=max(g)) for g in groups]
    inside=sum(' westInside=1.0000' in r for r in rows)/len(rows)
    return dict(starts_in_contact=' panelSolve=' in rows[0],ends_in_contact=' panelSolve=' in rows[-1],inside=inside,windows=windows,incomplete=bool(crash and (' panelSolve=' in rows[-1] or ' panelSolve=' in rows[0])),impact_frames=len(crash),impact_fps=impact_fps,driving=round(driving,3),signature=signature,workload=data.get('workload'),host=data['host'],n=len(times),fps=round(fps,2),
        median=statistics.median(times),p95=sorted(times)[math.ceil(.95*len(times))-1],
        builds=builds,cold=cold)

def assess(new,old=None,goal=None):
    errors=[]
    if new['cold']: errors.append('cold pipelines')
    if new['builds']>1+math.ceil((new['n']+20)/129): errors.append('TLAS churn')
    if goal and new['fps']<TARGET[goal]: errors.append('fps target')
    if goal and not new['workload']: errors.append('missing workload')
    if goal=='walk' and new['signature'][-1]: errors.append('wet walk')
    if goal=='rain' and not new['signature'][-1]: errors.append('missing water simulation')
    if goal in ('drive','crash') and new['driving']<.9: errors.append('less than 90% driving')
    if goal in ('rain','walk') and new['driving']>.05: errors.append('unexpected driving')
    if goal=='crash':
        if new['impact_frames']<10: errors.append('missing impact response')
        elif new['impact_fps']<TARGET[goal]: errors.append('impact fps target')
    if goal=='interior' and (new['inside']<.95 or new['driving']>.05):
        errors.append('insufficient interior coverage')
    if goal=='walk' and new['inside']: errors.append('unexpected interior')
    if new['workload'] is not None:
        w=new['workload']
        if goal=='rain' and not w['IV_FORCE_STORM']: errors.append('storm not forced')
        if goal in ('drive','crash') and w['CYBR_TEST_DRIVE'] is None: errors.append('missing driver')
        if any(w.get(k) for k in ('IV_SIDE_VIEW','IV_CHECK_SWEEP','IV_CONTACT_IMAGES','IV_POSE_VIEW','IV_CHECK_DEBRIS','CYBR_TEST_WEAPON')): errors.append('diagnostic run')
        if goal and w.get('IV_CHECK_AREA_TREE'): errors.append('query validation overhead')
        if w['CYBRVYBE_VERIFY_DEFORM']: errors.append('validation overhead')
    if old:
        if {k:v for k,v in (old['workload'] or {}).items() if v is not None}!={k:v for k,v in (new['workload'] or {}).items() if v is not None}:
            errors.append('different workload options')
        if abs(old['driving']-new['driving'])>.05: errors.append('different driving coverage')
        if old['signature']!=new['signature']: errors.append('different workloads')
        if new['fps']<old['fps']*.95: errors.append('throughput')
        if new['p95']>old['p95']*1.10: errors.append('tail latency')
    return errors

def compare_release(new,old,goal):
    # Regression checks and absolute goals answer separate questions.
    errors=assess(new,old)
    if new['n']!=old['n']: errors.append('different frame counts')
    if old['cold']: errors.append('cold reference')
    if new['impact_frames'] or old['impact_frames']:
        # Time-based routes diverge after the initial pile-up. Require two
        # complete responses. Retain ALL frames for overall throughput and p95.
        def first_pair(data):
            full=data['windows'][:-1] if data['ends_in_contact'] else data['windows']
            if data['starts_in_contact'] or len(full)<2:return None
            frames=sum(x['n'] for x in full[:2])
            if frames<10:return None
            return 1000*frames/sum(x['ms'] for x in full[:2])
        a,b=first_pair(new),first_pair(old)
        if not a or not b: errors.append('insufficient complete impacts')
        elif a<.95*b: errors.append('impact throughput')
    for value in (old,new):
        errors.extend(e for e in assess(value,goal=goal) if e not in
                      {'fps target','impact fps target','TLAS churn'})
    if new['builds']<=old['builds'] and 'TLAS churn' in errors: errors.remove('TLAS churn')
    return sorted(set(errors))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('run',type=Path)
    p.add_argument('--baseline',type=Path)
    p.add_argument('--goal',choices=TARGET)
    a=p.parse_args()
    current=read(a.run)
    errors=assess(current,read(a.baseline) if a.baseline else None,a.goal)
    print(json.dumps(dict(**current,failures=errors)))
    raise SystemExit(int(bool(errors)))
