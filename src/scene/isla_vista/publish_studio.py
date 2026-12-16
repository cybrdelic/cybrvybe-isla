"""Single Windows publisher for this checkout's existing Studio and CLI."""
import hashlib, json, os, shutil, subprocess, sys, time
from pathlib import Path
from contextlib import nullcontext

ROOT = Path(__file__).resolve().parents[3]
BUILD = ROOT/'build-fast'
STUDIO = BUILD/'cybrvybe_studio.exe'
CLI = BUILD/'cybrvybe_engine.exe'
LOG = BUILD/'publish-studio.log'

from studio_queue import schedule_restore, byte_lock, exclusive, reserve, status as queue_status, PUBLISH, GPU, signalled

def physical_memory():
    """Total and available physical bytes. Keep the original policy if unavailable."""
    if os.name != 'nt':
        return None
    import ctypes
    class Status(ctypes.Structure):
        _fields_ = [('length', ctypes.c_uint32), ('load', ctypes.c_uint32),
                    ('total', ctypes.c_uint64), ('available', ctypes.c_uint64),
                    ('other', ctypes.c_uint64 * 5)]
    status = Status(ctypes.sizeof(Status))
    if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        return status.total, status.available

def publication_resources(args, memory):
    # The scene pack alone occupies 3.3 GiB, before staging and compiler workers.
    # Take both tickets together so a large build cannot race a private game.
    build = args in ([], ['--keep-window'], ['--stage-profile']) or args[:1]==['--promote-profile']
    tight = memory and (memory[0] <= 16 * 1024**3 or memory[1] < 6 * 1024**3)
    return [PUBLISH, GPU] if args == ['--shaders'] or (build and tight) else [PUBLISH]

def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def inputs():
    # Include headers and shader includes. Ignore unrelated scene generation.
    files=[ROOT/'third_party/cybr-motion/CMakeLists.txt',ROOT/'CMakeLists.txt',ROOT/'assets/isla-air-v1.hdr',BUILD/'build.ninja']
    for base in ('src','shaders','third_party/cybr-motion/src','third_party/cybr-motion/include'):
        files.extend(p for p in (ROOT/base).rglob('*') if '.cache' not in p.parts and
                     p.suffix in {'.cpp','.h','.c','.hpp','.inl','.comp','.glsl','.rgen','.rmiss','.rchit','.rahit','.vert','.frag'})
    return {str(p.relative_to(ROOT)):digest(p) for p in sorted(files)}

def check(before,after):
    changed=[key for key in before.keys()|after.keys() if before.get(key)!=after.get(key)]
    if changed:
        raise RuntimeError(f'Build changed during publication. Rebuild with current sources. {changed[:4]}')

def stable(first):
    after=inputs()
    if first==after:
        return True
    changes=[k for k in first.keys()|after.keys() if first.get(k)!=after.get(k)]
    print('Incorporating edits during build',changes[:5],flush=True)
    return False

def seed_pipelines():
    from pipeline_seed import seed, seed_street
    try:
        seed_street(BUILD)
    except (OSError, ValueError, KeyError) as exc:
        print('Skipping optional street reuse', exc)
    try:
        return seed(BUILD)
    except OSError as exc:
        print('Keeping current shader cache', exc)
        return False

def prime_pipelines(status, cli, *, changing_host=False, shader_edit=False, gpu_reserved=False):
    if not signalled(BUILD, 'allow') or not signalled(BUILD, 'parked'):
        return
    # Keep the old host interactive during mixed C++ and shader builds.
    # Shader-only updates already reload inside Studio.
    if status != 3 and not (status == 0 and changing_host and shader_edit):
        return
    seeded = seed_pipelines()
    shaders = BUILD/'shaders'
    cache = shaders/'.cache/vulkan_pipelines.bin'
    source = [p for p in shaders.rglob('*') if '.cache' not in p.parts and
              p.suffix in {'.comp','.glsl','.rgen','.rmiss','.rchit','.rahit','.vert','.frag'}]
    if not source:
        return
    # Compact only during a build, keeping the last good blob until replacement.
    limit = 96 * 1024 * 1024
    # A matching completed donor has already done the expensive work.
    # The real game verifies each creation through Vulkan at launch.
    if seeded and cache.stat().st_size <= limit:
        return
    if not shader_edit and cache.is_file() and 0 < cache.stat().st_size <= limit and all(
            p.stat().st_mtime_ns <= cache.stat().st_mtime_ns for p in source):
        return
    # The offline cameras use this same lock. They warm the same pipelines.
    # Avoid competing with an existing render, or holding up a host update.
    try:
        with (nullcontext() if gpu_reserved else exclusive(BUILD/GPU,timeout=0)):
            if subprocess.run([STUDIO,'--isla-status']).returncode != status:
                return
            print('Priming changed Vulkan pipelines before publication',flush=True)
            with LOG.open('a') as log:
                env = os.environ.copy()
                if cache.is_file() and cache.stat().st_size > limit:
                    env['CYBRVYBE_FRESH_PIPELINES'] = '1'
                subprocess.run([cli,'--isla-prime'],cwd=BUILD,stdout=log,
                               stderr=subprocess.STDOUT,check=True,env=env)
    except TimeoutError:
        print('Offline renderer owns the GPU. Skipping duplicate shader preparation.')

CANDIDATE=BUILD/'profile-candidate.json'

def staged_shaders():
    files={p.name:digest(p) for p in (ROOT/'shaders').iterdir()
           if p.suffix in {'.comp','.glsl','.rgen','.rmiss','.rchit','.rahit','.vert','.frag'}}
    check(files,{name:digest(BUILD/'profile-shaders'/name) for name in files})
    return files

def candidate_files():
    manifest=json.loads(CANDIDATE.read_text())
    if inputs()!=manifest["inputs"]:
        raise RuntimeError('Source or build graph changed after staging')
    check(manifest["shaders"],staged_shaders())
    paths={p:p.with_suffix('.candidate.exe') for p in (STUDIO,CLI)}
    check(manifest["candidate"],{p.name:digest(staged) for p,staged in paths.items()})
    check(manifest["previous"],{p.name:digest(p) for p in paths})
    return paths

def verify_candidate(profiles):
    sys.path.insert(0,str(ROOT/'scripts'))
    from performance_gate import read,assess,compare_release
    stages=candidate_files()
    expected=digest(stages[STUDIO])
    compare=profiles[:1]==['--against-installed']
    if compare: profiles=profiles[1:]
    if len(profiles)!=(6 if compare else 3): raise ValueError('Supply walk, rain and crash runs in order for each host')
    for goal,folder in zip(('walk','rain','crash'),profiles):
        folder=Path(folder)
        data=read(folder)
        info=json.loads((folder/'result.json').read_text())
        if not info.get('candidate') or data['host']!=expected or info.get('candidate_manifest')!=digest(CANDIDATE):
            raise RuntimeError('Capture does not belong to this candidate')
        errors=assess(data,goal=goal)
        if compare:
            print('Absolute goal',goal,errors or 'PASS')
            old=read(Path(profiles[3+('walk','rain','crash').index(goal)]))
            if old['host']!=digest(STUDIO): raise RuntimeError('Reference host is not installed')
            errors=compare_release(data,old,goal)
        if errors: raise RuntimeError(f'{goal} failed {errors}')
    return stages

def publish_once(*, gpu_reserved=False):
    if sys.argv[1:2]==['--promote-profile']:
        verify_candidate(sys.argv[2:])
    if not (ROOT/'assets/isla-air-v1.hdr').exists():
        subprocess.run([sys.executable,Path(__file__).with_name('air.py')],check=True)
    previous={p.name:digest(p) for p in (STUDIO,CLI)}
    # Live gameplay changes have a separate atomic publish path.
    # Don't recompact the active Ninja log with a different Ninja version.
    # The graph also has CMake's own regeneration dependencies.
    dev=r'call C:\VSBuildTools\Common7\Tools\VsDevCmd.bat -arch=x64 -host_arch=x64 >nul && '
    graph_path=BUILD/'build.ninja'
    # Keep one Ninja binary for CMake regeneration and incremental builds.
    ninja=Path(sys.executable).parent/'Scripts/ninja.exe'
    if not ninja.exists():
        ninja=Path(shutil.which('ninja'))
    ninja=ninja.resolve().as_posix()
    cache=(BUILD/'CMakeCache.txt').read_text().replace(chr(92),'/')
    with LOG.open('a') as f:
        if ninja not in cache or not graph_path.exists() or any(p.stat().st_mtime_ns > graph_path.stat().st_mtime_ns
                for p in (ROOT/'CMakeLists.txt', BUILD/'CMakeCache.txt', ROOT/'third_party/cybr-motion/CMakeLists.txt')):
            subprocess.run(dev+f'cmake -S . -B build-fast "-DCMAKE_MAKE_PROGRAM:FILEPATH={ninja}"',cwd=ROOT,shell=True,
                           stdout=f,stderr=subprocess.STDOUT,check=True)
        if sys.argv[1:2] in (['--stage-profile'],['--promote-profile']):
            # A candidate must never silently install different live gameplay rules.
            sys.path.insert(0,str(ROOT/'scripts'))
            import build_play
            if not (build_play.folder/'isla_play.dll').exists() or (
                    build_play.folder/'source.sha256').read_text()!=build_play.fingerprint():
                raise RuntimeError('Publish and verify changed live gameplay separately before staging')
        else:
            subprocess.run([sys.executable,ROOT/'scripts/build_play.py'],cwd=ROOT,
                           stdout=f,stderr=subprocess.STDOUT,check=True)
    initial=inputs()
    receipt=BUILD/"published-studio.json"
    changed=set()
    staging=sys.argv[1:]==['--stage-profile']
    promote=sys.argv[1:2]==['--promote-profile']
    if receipt.exists():
        last=json.loads(receipt.read_text())
        previous_inputs=last.get("inputs",{})
        changed={k for k in previous_inputs.keys() | initial.keys() if previous_inputs.get(k)!=initial.get(k)}
        # Shader-only work updates the mapped renderer, even when a second
        # agent has just published controller rules. No executable handoff.
        render_changes=changed-{str(Path("src/gameplay/live_rules.cpp")),str(Path("src/gameplay/check_walk.cpp"))}
        if not staging and not promote and render_changes and all(Path(k).parts[0]=='shaders' for k in render_changes) and last.get('installed')==previous:
            import live_shaders
            live_shaders.publish(ROOT,BUILD,STUDIO,CLI,digest,check)
            prime_pipelines(subprocess.run([STUDIO,'--isla-status']).returncode, CLI, gpu_reserved=gpu_reserved)
            if not stable(initial):return False
            check(previous,{p.name:digest(p) for p in (STUDIO,CLI)})
            last.update(time=time.time(),inputs=initial)
            pending=receipt.with_suffix('.pending')
            pending.write_text(json.dumps(last,indent=2))
            pending.replace(receipt)
            return True
        if not staging and not promote and changed <= {str(Path("src/gameplay/live_rules.cpp")), str(Path("src/gameplay/check_walk.cpp"))} and last.get("installed")==previous:
            print("Already published",previous[STUDIO.name])
            return True
    # Mixed host/shader builds also need a preflight before Ninja syncs
    # assets into the installed directory. A successful C++ link alone
    # does not guarantee that the new shaders can initialize.
    if CLI.is_file() and any(Path(k).parts[0]=='shaders' for k in changed):
        import live_shaders
        live_shaders.publish(ROOT,BUILD,STUDIO,CLI,digest,check,verify_only=True)
    # Reuse configured compilation flags, dependencies and shader sync.
    # Link away from running binaries. Only promote a freshly linked result.
    if promote:
        stages=verify_candidate(sys.argv[2:])
        if subprocess.run([STUDIO,'--isla-status']).returncode!=3:
            raise RuntimeError('Tested promotion requires a closed desktop')
        subprocess.run(['cmake',f'-DSRC_DIR={ROOT/"shaders"}',f'-DDST_DIR={BUILD/"shaders"}',
                        '-P',ROOT/'scripts/sync_shaders.cmake'],check=True)
    else:
        graph=(BUILD/'build.ninja').read_text()
        # Every staged name is unique. Incremental linking cannot reuse its .ilk.
        graph=graph.replace('/subsystem:console /INCREMENTAL\n','/subsystem:console /INCREMENTAL:NO\n')
        if staging:
            old=f'-DDST_DIR="{BUILD.as_posix()}/shaders"'
            if old not in graph: raise RuntimeError('Unknown shader sync command')
            graph=graph.replace(old,f'-DDST_DIR="{BUILD.as_posix()}/profile-shaders"')
        stages={}
        for exe in (STUDIO,CLI):
            staged=exe.with_suffix(f'.publishing-{os.getpid()}.exe')
            graph=graph.replace(exe.name,staged.name)
            stages[exe]=staged
        (BUILD/'publish.ninja').write_text(graph)
        memory = physical_memory()
        jobs=1 if shutil.disk_usage(BUILD).free < 1024**3 or (memory and memory[1] < 2 * 1024**3) else 3
        command=dev+f'"{ninja}" -C build-fast -f publish.ninja -j {jobs} '
        with LOG.open('a') as f:
            subprocess.run(command+' '.join(p.name for p in stages.values()),cwd=ROOT,
                           shell=True,stdout=f,stderr=subprocess.STDOUT,check=True)
    if not stable(initial):
        for staged in stages.values():
            staged.unlink(missing_ok=True)
        return False
    check(previous,{p.name:digest(p) for p in stages})
    status=subprocess.run([stages[STUDIO],'--isla-status']).returncode
    if status not in (0,3):
        raise RuntimeError('Staged Studio failed status check')
    shader_edit=any(Path(k).parts[0]=='shaders' for k in changed)
    if staging:
        saved={}
        for target,tmp in stages.items():
            path=target.with_suffix('.candidate.exe')
            tmp.replace(path)
            saved[target.name]=digest(path)
        pending=CANDIDATE.with_suffix('.pending')
        pending.write_text(json.dumps(dict(inputs=initial,shaders=staged_shaders(),candidate=saved,previous=previous,time=time.time())))
        pending.replace(CANDIDATE)
        print('Staged for private testing',saved[STUDIO.name])
        return True
    changing_host='--keep-window' not in sys.argv
    if status==3 or (changing_host and shader_edit):
        prime_pipelines(status, stages[CLI], changing_host=changing_host, shader_edit=shader_edit, gpu_reserved=gpu_reserved)
        if not stable(initial):
            for staged in stages.values():
                staged.unlink(missing_ok=True)
            return False
        status=subprocess.run([stages[STUDIO],'--isla-status']).returncode
        if status not in (0,3):
            raise RuntimeError('Studio status unavailable after pipeline preparation')
    # Windows allows renaming a mapped image, but not overwriting it.
    # Keep the old file alive for open sessions. Never terminate Studio.
    backup=BUILD/'previous-studio'
    backup.mkdir(exist_ok=True)
    for exe in stages:
        shutil.copy2(exe,backup/exe.name)
    check(previous,{p.name:digest(p) for p in stages})
    if not stable(initial): return False
    promoted=[]
    try:
        for exe in (CLI,STUDIO):
            try:
                stages[exe].replace(exe)
            except PermissionError:
                old=backup/(exe.stem+'.'+str(time.time_ns())+'.exe')
                exe.rename(old)
                try:
                    stages[exe].rename(exe)
                except OSError:
                    old.rename(exe)
                    raise
            promoted.append(exe)
    except OSError:
        for exe in reversed(promoted):
            (backup/exe.name).replace(exe)
        raise

    state=dict(time=time.time(),previous=previous,installed={p.name:digest(p) for p in stages},inputs=initial)
    pending=receipt.with_suffix('.pending')
    pending.write_text(json.dumps(state,indent=2))
    pending.replace(receipt)
    print('Published shared Studio',state['installed'][STUDIO.name],len(initial),'inputs')

    if not stable(initial): return False
    if status==0 and '--keep-window' not in sys.argv:
        transfer=subprocess.run([STUDIO,'--isla-upgrade']).returncode
        print('Queued safe host handoff' if transfer==0 else 'Legacy session remains open')
        if transfer==0: schedule_restore(BUILD,after_upgrade=True)
    return True

def handoff_installed(expected):
    """Finish a --keep-window verification only if that exact build still owns the slot."""
    installed=json.loads((BUILD/'published-studio.json').read_text())['installed']
    if expected!=installed[STUDIO.name] or digest(STUDIO)!=expected:
        raise RuntimeError('A newer build was published. Leaving that session alone.')
    if subprocess.run([STUDIO,'--isla-status']).returncode==3:
        print('No running desktop to hand off')
        return
    subprocess.run([STUDIO,'--isla-upgrade'],check=True)
    schedule_restore(BUILD,after_upgrade=True)
    print('Queued safe host handoff for verified build',expected[:12])

def ensure_navigation():
    """Build the optional first-view cache once, never in the shortcut process."""
    target=BUILD/'isla-navigation.bin'
    if target.is_file():
        with target.open('rb') as f:
            if f.read(8)==b'IVNAV002':
                return
    if not (ROOT/'renders/6570/growth/assets/isla_vista/block.gltf').is_file():
        return
    if shutil.disk_usage(BUILD).free < 256*1024*1024:
        print('Low storage, leaving navigation on the regular renderer')
        return
    with LOG.open('a') as log:
        result=subprocess.run([sys.executable,Path(__file__).with_name('navigation_cache.py')],
                              cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
    if result.returncode:
        print('Navigation bake unavailable. Studio will use the regular renderer.')

def restore_standby():
    # Coalesce the end of a batch. Do not take a GPU ticket while workers are queued.
    marker=BUILD/'restore-standby.request'
    try:
        with byte_lock(BUILD/'standby-restore.lock',0):
            for _ in range(30):
                if marker.exists(): break
                time.sleep(.1)
            if not marker.exists(): return
            if time.time()-marker.stat().st_mtime>1800:
                marker.unlink(missing_ok=True)
                return
            # New reservations get priority. Their release schedules a fresh check.
            for _ in range(6):
                time.sleep(1)
                if any(GPU in j['resources'] for j in queue_status(BUILD)): return
            if not marker.exists(): return
            prepare_game()
            if subprocess.run([STUDIO,'--isla-status']).returncode==0:
                marker.unlink(missing_ok=True)
    except TimeoutError:
        pass  # Another release is already coordinating the same request.


def prepare_game(*, allow_agents=False):
    # Run only after the publisher has released its lock. A local render
    # can take minutes. Do not block other agents or start a second host.
    if os.getenv('CYBRVYBE_DISABLE_STANDBY') or os.getenv('CYBRVYBE_LIVE_CHECK'):
        return
    growth=ROOT/'renders/6570/growth'
    if not (growth/'assets/isla_vista/block.gltf').is_file():
        return
    try:
        # Explicit desktop startup and restoring the user's parked game
        # precede the new host's events. Neither is an agent render.
        with reserve(BUILD,[PUBLISH,GPU],timeout=420,label='Prepare desktop game',desktop=True):
            if subprocess.run([STUDIO,'--isla-status']).returncode != 3:
                return
            seed_pipelines()
            proc = subprocess.Popen([STUDIO,'--scene','isla-vista','--realtime',
                '--cam-preset','32','--width','1280','--height','960','--scale','1',
                '--dlss','rr','--isla-avatar','--isla-ready',
                *(['--allow-agent-rendering'] if allow_agents else [])],cwd=growth,
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            # Wait for ownership, then let the in-process Preparing event
            # coordinate offline renderers. The first shortcut may wake it.
            for _ in range(40):
                if proc.poll() is not None or subprocess.run([STUDIO,'--isla-status']).returncode == 0:
                    break
                time.sleep(.25)
    except TimeoutError:
        print('GPU busy, leaving launch to the next shortcut request')

def publish(*, gpu_reserved=False):
    if os.getenv("CYBRVYBE_NAVIGATION_PREVIEW"):
        ensure_navigation()
    # Coalesce queued callers. Only the lock owner touches shared outputs.
    for _ in range(8):
        if publish_once(gpu_reserved=gpu_reserved):
            return
        time.sleep(.35)
    raise RuntimeError('Source still changing after eight incremental passes')

if __name__=='__main__':
    if sys.argv[1:]==['--restore-standby']:
        restore_standby()
        raise SystemExit(0)
    if sys.argv[1:] in (['--prepare-game'], ['--prepare-game','--allow-agent-rendering']):
        prepare_game(allow_agents='--allow-agent-rendering' in sys.argv)
        raise SystemExit(0)
    if sys.argv[1:]==['--status']:
        print(json.dumps(queue_status(BUILD),indent=2))
        raise SystemExit(0)
    request = publication_resources(sys.argv[1:],physical_memory())
    with reserve(BUILD,request,label='Studio '+(' '.join(sys.argv[1:]) or 'publish'),
                 cpu_only=sys.argv[1:] in ([], ['--keep-window'],['--stage-profile']) or sys.argv[1:2]==['--promote-profile'], private=False):
        if len(sys.argv)==3 and sys.argv[1]=='--handoff-installed':
            handoff_installed(sys.argv[2])
        elif sys.argv[1:]==['--seed-game']:
            seed_pipelines()
        elif sys.argv[1:] in (['--shaders'], ['--check-shaders']):
            import live_shaders
            live_shaders.publish(ROOT,BUILD,STUDIO,CLI,digest,check,sys.argv[1]=='--check-shaders')
        elif len(sys.argv)==1 or sys.argv[1:] in (['--keep-window'],['--stage-profile']) or sys.argv[1:2]==['--promote-profile']:
            publish(gpu_reserved=GPU in request)
        else:
            raise SystemExit('Expected --shaders, --check-shaders, --keep-window or no arguments')

        # Only a normal idle publish should fill the resident session. Checks
        # and explicit --keep-window runs never launch or focus a game.
        if (len(sys.argv)==1 and signalled(BUILD,'allow') and not os.getenv('CYBRVYBE_DISABLE_STANDBY')
                and subprocess.run([STUDIO,'--isla-status']).returncode == 3):
            with LOG.open('a') as log:
                subprocess.Popen([sys.executable,Path(__file__).resolve(),'--prepare-game'],
                    cwd=ROOT,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,
                    creationflags=subprocess.CREATE_NO_WINDOW)
