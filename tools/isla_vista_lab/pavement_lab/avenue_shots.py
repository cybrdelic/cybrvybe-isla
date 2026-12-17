"""Private snapshots using the Studio agent's isolation, GPU reservation and daemon."""
import sys,os,time,json,shutil,uuid,subprocess,re,tempfile,hashlib
from pathlib import Path
here=Path(__file__).resolve().parent
root=here.parents[3]
sys.path[:0]=[str(here.parent),str(root/'scripts')]
from studio_agent import snapshot,BUILD,PUBLISH,GPU,reserve,private_pipeline_cache,digest
from front_install import stage,lab
from PIL import Image
work=lab/'avenue'
def bend(s):
    knots=[(-155,13.45),(-95,2.6),(-83,.92),(-71,.58),(-21,.11),(-10,0),(110,0),(144,-.19),(169,-.035),(197,-.03)]
    for (a,u),(b,v) in zip(knots,knots[1:]):
        if s<=b:return u+(s-a)*(v-u)/(b-a)
    return -.03
def loc(s,t,h):
    d=t+bend(s)
    x=(s-.17665*(d+9.163))/1.01549
    y=-(d+9.163+.17665*s)/1.01549
    return f'{78.44403915+.99999171*x+.00407279*y:.5f},{h-.482:.4f},{14.31955355+.00407279*x-.99999171*y:.5f}'
def shot(a,b,f):return loc(*a)+' '+loc(*b)+' '+str(f)
views={
'Block':shot((24,4.3,1.65),(12,2.2,.68),24),
'Joint':shot((-30.22,1.12,.48),(-32.1,.095,.025),36),
'Sink':shot((44.8,1.76,.52),(42,.31,.02),35),
'Lift':shot((65.94,6.32,.33),(64,7.29,.05),38),
'Ravel':shot((-58.47,5.64,.8),(-60,7.04,.03),35),
'Ruts':shot((86.7,1.04,.41),(79,2.64,.05),30),
'Split':shot((111.2,3.01,1.5),(109,3.4,0),25),
'Fatigue':shot((-11.2,3.29,1.25),(-13,1.9,.01),28),
'Holes':shot((11.85,2.78,.73),(9.96,1.86,-.01),34),
'WestBend':shot((-137,5.5,1.68),(-124,2.8,.33),24),
'Crossing':shot((-79,3.3,1.44),(-93,4.95,.8),26),
'West':shot((-53,2.8,1.36),(-39,5.9,.46),25),
'Pair':shot((-8,4.55,1.38),(-15,2,.02),28),
'Central':shot((36,4.31,1.41),(46,2.11,.32),24),
'East':shot((71,4.4,1.45),(60,6.55,.23),27),
'Overlook':shot((115,3.1,5.7),(96,4.6,.04),25),
'Junction':shot((150,4.9,1.38),(136,2.54,.5),24),
'End':shot((184,4.8,1.55),(169,2.18,.38),24),
'Return':shot((8.25,1.12,.49),(9.96,1.79,.02),35),
'Above':shot((13,4.12,10.8),(7.8,3.7,0),24),
'Repeat':shot((11.85,2.78,.73),(9.96,1.86,-.01),34)}
def capture(label,keys):
    path=work/label
    path.mkdir(exist_ok=True)
    cwd=lab if label=='before' else work/'district'
    source=cwd/'assets/isla_vista/block.gltf'
    assert source.exists()
    identity=digest(source)
    env=dict(os.environ,CYBRVYBE_AGENT_SESSION=uuid.uuid4().hex,CYBRVYBE_LIVE_CHECK='1')
    for k in ('CYBRVYBE_CHECK_STUDY','CYBRVYBE_CHECK_WALK','CYBRVYBE_PROFILE','CYBRVYBE_BASELINE'):env.pop(k,None)
    renderdir=work/'host'
    if not renderdir.exists():
        with reserve(BUILD,[PUBLISH],label='Del Playa road snapshot',timeout=5400):
            with tempfile.TemporaryDirectory(dir=work,ignore_cleanup_errors=True) as tmp:
                f=Path(tmp)/'copy';f.mkdir()
                snapshot(f,False)
                f.rename(renderdir)
    exe=renderdir/'cybrvybe_studio.exe'
    rec=dict(scene=identity,host=digest(exe),views={k:views[k] for k in keys},preset=32)
    (path/'receipt.json').write_text(json.dumps(rec,indent=2))
    cmd=[exe,'--scene','isla-vista','--cam-preset','32','--realtime','--daemon','--width','1344','--height','896','--scale','1','--dlss','rr']
    from render_priority import run_render, Preempted
    # Only accept shots the daemon confirmed and PIL can verify. A desktop
    # wake may interrupt loading, GPU submission or an individual PNG write.
    start=time.time()
    pending=list(keys)
    deadline=time.monotonic()+5400
    (path/'engine.log').write_text('')
    while pending:
        if time.monotonic() >= deadline:
            raise TimeoutError('Road render waiting for standby')
        if digest(source)!=identity:
            raise RuntimeError('Scene changed while waiting for the desktop')
        commands=['scale 1']
        for k in pending:
            commands.extend(['cam '+views[k],'shot static 32 '+(path/(k+'.png')).as_posix()])
        commands+=['quit','']
        interrupted=False
        offset=(path/'engine.log').stat().st_size
        try:
            with reserve(BUILD,[GPU],label='Road panorama '+label,private=True,
                         timeout=max(0,deadline-time.monotonic())) as device:
                try:private_pipeline_cache(BUILD,renderdir/'shaders')
                except OSError:pass
                with (path/'engine.log').open('a') as log:
                    rc=run_render(device,cmd,commands='\n'.join(commands),log=log,
                                  cwd=cwd,env=env,timeout=1750)
        except Preempted:
            interrupted=True
        with (path/'engine.log').open('rb') as log:
            log.seek(offset)
            confirmed=[l for l in log if b'OK shot' in l]
        if not interrupted and (rc or len(confirmed)!=len(pending)):
            raise RuntimeError('Review engine.log')
        done=set()
        for k in pending:
            f=path/(k+'.png')
            if not any(l.rstrip().endswith(('/'+f.name).encode()) for l in confirmed):
                continue
            if f.is_file() and f.stat().st_mtime>=start-1:
                with Image.open(f) as im:
                    if im.size!=(1344,896): raise ValueError('Invalid road frame')
                    im.verify()
                done.add(k)
        if not interrupted and len(done)!=len(pending):
            raise RuntimeError('Unconfirmed road frame')
        pending=[k for k in pending if k not in done]
    assert identity==digest(source)
    for k in keys:
        file=path/(k+'.png')
        assert file.stat().st_mtime>=start-1
        with Image.open(file) as im:
            assert im.size==(1344,896)
            im.convert('RGB').save(path/(k+'.jpg'),quality=94,subsampling=0)
    print('Verified',label,len(keys),identity[:12],flush=True)
if __name__=='__main__':
    label=sys.argv[1]
    capture(label,sys.argv[2:] or (['Block','Joint','Lift','Fatigue','Holes','West','End','Repeat'] if label=='before' else list(views)))
