"""Request a shared view or run a private game check without driving the desktop."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys
import tempfile
import time
import uuid

root = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src/scene/isla_vista'))
from publish_studio import BUILD, STUDIO, digest
from pipeline_seed import private_pipeline_cache
from studio_queue import PUBLISH, GPU, reserve, exclusive, status, signalled
from shared_view import host, submit


def snapshot(folder, working, candidate=False):
    exe = folder/STUDIO.name
    if candidate:
        from publish_studio import candidate_files
        shutil.copy2(candidate_files()[STUDIO],exe)
    else:
        shutil.copy2(STUDIO,exe)
    if b'CYBRVYBE_AGENT_SESSION' not in exe.read_bytes():
        raise RuntimeError('Publish a session-aware build first')
    for dll in BUILD.glob('*.dll'):
        shutil.copy2(dll,folder/dll.name)
    # All shader writes, including cache pruning, go to this temporary copy.
    shutil.copytree(BUILD/('profile-shaders' if candidate else 'shaders'),folder/'shaders')
    if candidate and (BUILD/'shaders/.cache').is_dir():
        shutil.copytree(BUILD/'shaders/.cache',folder/'shaders/.cache',dirs_exist_ok=True)
    if working:
        for p in (root/'shaders').iterdir():
            if p.is_file():
                shutil.copy2(p,folder/'shaders'/p.name)
    return exe


def action_report(log,frames):
    samples={}
    stages={}
    for line in log.splitlines():
        if 'ActionStage ' in line:
            fields=dict(re.findall(r'(\w+)=([0-9a-zA-Z.]+)',line))
            if 'stage' in fields:
                stages[fields.pop('stage')]=fields
        elif 'Action frame=' in line:
            fields=dict(re.findall(r'(\w+)=([0-9.]+)',line))
            samples[int(fields.pop('frame'))]=fields
    for n,key,want in [(7,'marker',1),(9,'screen',3),(14,'screen',1),(31,'slot',1),(35,'stunt',4)]:
        if n<=frames and int(samples.get(n,{}).get(key,-1))!=want:
            raise RuntimeError(f'Play check failed at frame {n} for {key}: {samples.get(n)}')
    if frames>=31 and not (int(samples[31]['ammo'])<24 and float(samples[31]['reload'])>0):
        raise RuntimeError('No shot or reload was observed')
    if stages:
        # Frame-rate-independent stunt/landing checks (handles 60 FPS and 105+ FPS cleanly!)
        if frames>=160 and int(stages.get('land1',{}).get('grounded',-1))!=1:
            raise RuntimeError(f'Play check failed waiting for stunt1 landing: {stages}')
        for idx,want_stunt in [(1,4),(2,1),(3,3)]:
            sk=f'stunt{idx}'
            if sk in stages and int(stages[sk].get('stunt',-1))!=want_stunt:
                raise RuntimeError(f'Play check failed for {sk}: {stages[sk]}')
            lk=f'land{idx}'
            if lk in stages and int(stages[lk].get('grounded',-1))!=1:
                raise RuntimeError(f'Play check failed for {lk}: {stages[lk]}')
    else:
        for n,key,want in [(90,'grounded',1),(93,'stunt',1),(148,'grounded',1),(150,'stunt',3),(205,'grounded',1)]:
            if n<=frames and int(samples.get(n,{}).get(key,-1))!=want:
                raise RuntimeError(f'Play check failed at frame {n} for {key}: {samples.get(n)}')
    return samples


def run(args):
    solo = getattr(args,'solo_profile',False)
    if solo and not getattr(args,'profile',None):
        raise ValueError('--solo-profile requires --profile')
    # Legacy programmatic callers consume game.log and presented frame counts.
    # Only the CLI infers a view request from a bare camera preset.
    renderer = getattr(args, 'renderer', 'private')
    isolated = any(getattr(args, key, False) for key in (
        'actions', 'camera_check', 'momentum_check', 'walk', 'avatar', 'hud', 'profile',
        'frame_gen', 'working_shaders', 'daylight', 'render_check'))
    if renderer == 'auto':
        renderer = 'private' if isolated else 'shared'
    if isolated and renderer == 'shared':
        raise ValueError('Game, profile, scene and shader overrides require a private check')
    camera = getattr(args, 'camera', None)
    samples = getattr(args, 'samples', None)
    if renderer == 'private' and (camera or samples is not None):
        raise ValueError('Custom cameras and sample counts require a shared view')
    token=uuid.uuid4().hex
    label=args.name+'-'+token[:10]
    result=root/'out/agents'/label
    result.mkdir(parents=True)
    if renderer == 'shared':
        return submit(result, token, args.preset, args.frames if samples is None else samples,
                      camera, digest, getattr(args, 'session', 'desktop'))
    env=dict(os.environ,CYBRVYBE_LIVE_CHECK='1',CYBRVYBE_AGENT_SESSION=token,
             CYBRVYBE_CHECK_STUDY='1')
    profile=getattr(args,'profile',None)
    env.pop('CYBRVYBE_BASELINE',None)
    env.pop('CYBRVYBE_PROFILE',None)
    env.pop('CYBRVYBE_RENDER_REFERENCE',None)
    env.pop('CYBRVYBE_RENDER_CHECK',None)
    compare=getattr(args,'render_check',None)
    if compare:
        if profile:
            raise ValueError('Fixed visual comparisons cannot measure frame rates')
        env['CYBRVYBE_RENDER_CHECK']='1'
        if compare=='reference':
            env['CYBRVYBE_RENDER_REFERENCE']='1'
    if profile:
        env['CYBRVYBE_PROFILE']='1'
        if profile=='baseline':
            env['CYBRVYBE_BASELINE']='1'
    env.pop('CYBRVYBE_CHECK_WALK',None)
    env.pop('CYBRVYBE_CHECK_ACTIONS',None)
    for flag in ('CAMERA','MOMENTUM'):
        env.pop('CYBRVYBE_CHECK_'+flag,None)
    if getattr(args,'momentum_check',False):
        args.walk=True
        env['CYBRVYBE_CHECK_MOMENTUM']='1'
    if getattr(args,'actions',False):
        args.walk=True
        env['CYBRVYBE_CHECK_ACTIONS']='1'
    if getattr(args,'camera_check',False):
        args.walk=True
        env['CYBRVYBE_CHECK_CAMERA']='1'
    if getattr(args,'hud',False):
        env['CYBRVYBE_CAPTURE_HUD']='1'
    if args.walk:
        env['CYBRVYBE_CHECK_WALK']='1'
    print('Private session',result,flush=True)
    # Snapshot the installed host separately. A waiting GPU job never owns
    # the publisher lock. No files in the shared build get replaced here.
    with tempfile.TemporaryDirectory(dir=result,ignore_cleanup_errors=True) as tmp:
        folder=Path(tmp)
        with reserve(BUILD,[PUBLISH],label=label+' snapshot'):
            candidate=getattr(args,'candidate',False)
            if candidate and (not solo or profile!='play' or args.working_shaders):
                raise ValueError('Candidate testing requires isolated Play and staged shaders')
            exe=snapshot(folder,args.working_shaders,candidate)
            if candidate: manifest=digest(BUILD/'profile-candidate.json')
        def command(flag,environment=env):
            return sp.run([exe,flag],cwd=folder,env=environment,timeout=30).returncode
        args_game=[exe,'--scene','isla-vista','--realtime','--dlss','rr','--width','1280' if profile else '768',
                   '--height','960' if profile else '576','--cam-preset',str(args.preset),'--exit-after-frames',
                   str(args.frames),'--capture-on-exit',result/'frame.png']
        if getattr(args,'frame_gen',False):
            args_game.append('--dlss-fg')
        if args.walk or args.avatar:
            args_game.append('--isla-avatar')
        daylight=getattr(args,'daylight',None)
        if daylight:
            from daylight_study import modes
            args_game.extend(modes[daylight])
        with reserve(BUILD,[GPU],label=label+(' profile' if profile else ' game'),
                     profile=bool(profile),private=True,solo=solo,timeout=30 if solo else 2400) as device:
            if command('--isla-status')!=3:
                raise RuntimeError('Duplicate game session')
            try:
                private_pipeline_cache(BUILD,folder/'shaders')
            except OSError as exc:
                print('Skipping optional private cache',exc)
            start=time.monotonic()
            log=folder/'cybrvybe_engine.log'
            device.check(inventory=True)
            proc=sp.Popen(args_game,cwd=folder,env=env,stdin=sp.DEVNULL)
            try:
                device.check(proc.pid,inventory=True)
                # A probe with an unrelated ID must never find this process.
                deadline=start+120
                while command('--isla-status')!=0:
                    device.check(proc.pid,inventory=bool(profile))
                    if proc.poll() is not None or time.monotonic()>deadline:
                        raise RuntimeError('Private session failed to register')
                    time.sleep(.1)
                other=dict(env,CYBRVYBE_AGENT_SESSION=uuid.uuid4().hex)
                if command('--isla-status',other)!=3:
                    raise RuntimeError('Game events leaked across IDs')
                while proc.poll() is None and time.monotonic()-start < 600:
                    device.check(proc.pid, inventory=bool(profile))
                    time.sleep(.1)
                if proc.wait(timeout=max(1,600-(time.monotonic()-start)))!=0:
                    raise RuntimeError('Game check failed or yielded to the desktop')
                device.check(inventory=bool(profile))
                if profile and (device.observed != {proc.pid} or device.checks < 2):
                    raise RuntimeError('Unable to confirm renderer isolation')
            finally:
                if proc.poll() is None:
                    proc.terminate()
                    proc.wait(timeout=30)
                if profile and (folder/'profile.txt').exists():
                    shutil.copy2(folder/'profile.txt',result/'profile.txt')
                if log.exists():
                    shutil.copy2(log,result/'game.log')
            data=(result/'game.log').read_text(errors='replace')
            shot=result/'frame.png'
            if 'First interactive frame' not in data or not shot.is_file() or 'Navigation presented' in data:
                raise RuntimeError('Missing gameplay output')
            receipt=dict(session=token,host=digest(exe),preset=args.preset,frames=args.frames,
                         seconds=round(time.monotonic()-start,3),frame=digest(shot),
                         mode='walk' if args.walk else 'avatar' if args.avatar else 'editor')
            if compare:
                receipt.update(render_check=compare,simulation_step='1/60')
            if candidate: receipt.update(candidate=True,candidate_manifest=manifest)
            if profile:
                from street_profile import summarize
                receipt.update(profile=profile,frame_gen_requested=getattr(args,'frame_gen',False),measurements=summarize(result),
                               isolation=dict(closed_desktop=solo, renderer_pids=sorted(device.observed),
                                              released_hosts=sorted(device.control), checks=device.checks))
            if getattr(args,'actions',False):
                receipt.update(mode='actions',inputs=action_report(data,args.frames))
            if daylight:
                receipt.update(daylight=daylight,lighting_args=modes[daylight])
            if re.search(r'normal creations [1-9]',data):
                try:
                    private_pipeline_cache(BUILD,folder/'shaders',save=True)
                except OSError as exc:
                    print('Keeping prior pipeline donor',exc)
            if profile:
                receipt['workload']={k:env.get(k) for k in (
                    'IV_FORCE_STORM','IV_CPU_RAIN','CYBR_TEST_DRIVE','CYBR_TEST_DRIFT',
                    'CYBRVYBE_VERIFY_DEFORM','IV_SERIAL_TRAFFIC','IV_ASYNC_TRAFFIC','IV_SERIAL_PANELS','IV_MATCH_DESKTOP',
                    'IV_CPU_PANELS','IV_COMBINED_WET_GI','IV_FIXED_GEOMETRY','IV_LINEAR_LONG_RAYS','IV_CHECK_AREA_TREE','IV_EAGER_GEOMETRY','IV_STREAM_GEOMETRY','IV_SHORT_REFITS','IV_VERIFY_CUTS','IV_SIDE_VIEW','IV_CHECK_SWEEP','IV_BOX_SWEEP','IV_CONTACT_IMAGES','IV_POSE_VIEW','IV_LINEAR_DEBRIS','IV_CHECK_DEBRIS','CYBR_TEST_WEAPON','IV_WEST_INTERIOR')}
            (result/'result.json').write_text(json.dumps(receipt,indent=2))
            print('PASS',label,receipt['seconds'],'s',shot,flush=True)
            return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--name',default='check')
    p.add_argument('--renderer',choices=['auto','shared','private'],default='auto',
                   help='Default to shared preset views. Gameplay and override checks run privately.')
    p.add_argument('--samples',type=int,help='Shared path samples, 1 to 256. Defaults to --frames.')
    p.add_argument('--camera',type=float,nargs=7,metavar=('X','Y','Z','TX','TY','TZ','MM'),
                   help='Shared eye, look-at target and focal length. Other lens settings come from the preset.')
    p.add_argument('--session',default='desktop',help='Shared Studio host namespace')
    p.add_argument('--preset',type=int,default=32)
    p.add_argument('--frames',type=int,default=24)
    p.add_argument('--actions',action='store_true',help='Private Play input sequence. Use 210 frames for both side flips and the backflip.')
    p.add_argument('--solo-profile',action='store_true',help='Explicit one-shot profile with Studio closed. Never enables background rendering.')
    p.add_argument('--profile',choices=['baseline','play'],help='Time real 1280 x 960 presents and passes in a private run.')
    p.add_argument('--candidate',action='store_true',help='Profile the staged executable and shaders')
    p.add_argument('--performance-baseline',type=Path,help='Check a matching warmed private Play run after capture')
    p.add_argument('--performance-goal',choices=['walk','drive','rain','crash','interior'])
    p.add_argument('--render-check',choices=['reference','optimized'],help='Fixed-step visual check without timing instrumentation.')
    p.add_argument('--hud',action='store_true',help='Capture the presented SDR HUD on the final frame.')
    p.add_argument('--momentum-check',action='store_true',help='Walk into a front flip and release movement. Use 96 frames.')
    p.add_argument('--camera-check',action='store_true',help='Drive aim, stick click, movement and return to shoulder in a private session.')
    p.add_argument('--frame-gen',action='store_true',help='Request DLSS 2x generation in this private session.')
    p.add_argument('--walk',action='store_true')
    p.add_argument('--avatar',action='store_true')
    p.add_argument('--working-shaders',action='store_true')
    p.add_argument('--daylight',choices=['studio','sun','clearfilm','pacific'],
                   help='Private lighting comparison. Applies only to the copied host.')
    p.add_argument('--status',action='store_true')
    args=p.parse_args()
    if sum((args.actions,args.camera_check,args.momentum_check))>1:
        p.error('Choose one scripted input sequence')
    if args.status:
        info = status(BUILD)
        info.append(dict(tool='Studio render switch',enabled=signalled(BUILD,'allow'),
                         standby=signalled(BUILD,'parked')))
        ready = host(args.session)
        if ready:
            info.append(dict(tool='Shared renderer', host=ready.name, requests=len(list(ready.glob('*.request')))))
        print(json.dumps(info,indent=2))
    elif not re.fullmatch('[a-zA-Z0-9_-]{1,40}',args.name) or not 12<=args.frames<=1800:
        p.error('Use a simple name and 12 to 1800 frames')
    else:
        gate=args.performance_baseline or args.performance_goal
        if gate and (not args.solo_profile or args.profile!='play' or args.frames<140 or args.frame_gen):
            p.error('Performance checks require --solo-profile --profile play and 140 or more frames with generation off')
        folder=run(args)
        if gate:
            from performance_gate import assess,read
            current=read(folder)
            previous=read(args.performance_baseline) if args.performance_baseline else None
            errors=assess(current,previous,args.performance_goal)
            report=dict(current=current,previous=previous,goal=args.performance_goal,failures=errors)
            (folder/'gate.json').write_text(json.dumps(report,indent=2))
            print('Performance check',errors or 'PASS')
            raise SystemExit(int(bool(errors)))
