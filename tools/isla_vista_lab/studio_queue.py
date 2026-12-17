"""FIFO for cooperating Studio tools, with kernel locks for older clients."""
import contextlib
import ctypes
import json
import msvcrt
import os
from pathlib import Path
import sys
import subprocess
import time
import uuid

GPU='frontage-gpu.lock'
PUBLISH='publish-studio.lock'


def event_name(build, kind):
    return 'Local\\IV.Render.' + kind + '.' + build.resolve().as_posix().lower().replace('/', '|')


def signalled(build, kind):
    # A manual-reset event owned by the desktop. A crash or exit cannot
    # leave a persistent file enabling unattended jobs on the next launch.
    kernel = ctypes.windll.kernel32
    kernel.OpenEventW.restype = ctypes.c_void_p
    raw = kernel.OpenEventW(0x00100000, False, event_name(build, kind))
    if not raw:
        return False
    handle = ctypes.c_void_p(raw)
    try:
        return kernel.WaitForSingleObject(handle, 0) == 0
    finally:
        kernel.CloseHandle(handle)


def block_reason(record, enabled, parked):
    if GPU not in record['resources'] or record.get('cpu_only') or record.get('desktop'):
        return None
    if record.get('solo') and record.get('profile'):
        # Explicit closed-Studio measurement. The launcher additionally
        # checks the real process inventory under the GPU lock.
        return 'Close Studio before an exclusive profile' if enabled or parked else None
    if not enabled:
        return 'Allow agent rendering is off or Studio is closed'
    if not parked:
        return 'Desktop has priority until standby'
    return None


@contextlib.contextmanager
def byte_lock(path, timeout, offset=0):
    with path.open('a+b') as f:
        end=time.monotonic()+timeout
        while True:
            f.seek(offset)
            try:
                msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
                break
            except OSError:
                if time.monotonic()>=end:
                    raise TimeoutError(f'Busy: {path.name}') from None
                time.sleep(.025)
        try:
            yield
        finally:
            f.seek(offset)
            msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)


def jobs(folder):
    # Called under the short queue lock. Each owner holds a byte beyond
    # the JSON record for its lifetime. Kernel cleanup handles crashes.
    result=[]
    for p in sorted(folder.glob('*.job')):
        try:
            with byte_lock(p,0,16384):
                pass
        except TimeoutError:
            data=json.loads(p.read_text())
            data['seconds']=round(max(0,time.time()-data.pop('started')),1)
            result.append(data)
        else:
            p.unlink(missing_ok=True)
    return result


def status(build):
    folder=build/'studio-queue'
    folder.mkdir(exist_ok=True)
    with byte_lock(folder/'gate.lock',10):
        rows = jobs(folder)
        enabled, parked = signalled(build,'allow'), signalled(build,'parked')
        for row in rows:
            reason = block_reason(row, enabled, parked)
            if reason:
                row['gate'] = reason if row['state']=='waiting' else 'Draining current job'
        return rows


@contextlib.contextmanager
def reserve(build, names, timeout=2400, label=None, *, profile=False, cpu_only=False, desktop=False, solo=False, private=None):
    """Acquire the complete set together, never wait holding half a request."""
    names=sorted(set(names))
    # Legacy offline clients use exclusive(frontage-gpu.lock). They also
    # need a device transfer. Publishers and desktop actions explicitly opt
    # out when no new renderer will be created.
    if private is None:
        private = GPU in names and not (cpu_only or desktop) and build.resolve()==Path(__file__).resolve().parents[3]/'build-fast'
    if solo and (not private or not profile):
        raise ValueError('Solo mode requires a private profile')
    if private and (GPU not in names or cpu_only or desktop):
        raise ValueError('Private rendering requires the GPU lock')
    if not names or not set(names)<={GPU,PUBLISH}:
        raise ValueError(names)
    if os.getenv("CODEX_THREAD_ID") and not os.getenv("CYBRVYBE_AGENT_SESSION"):
        print("Isla Vista agent notice: desktop reserved for user. For private game checks use python scripts/studio_agent.py --name mytask --walk. Headless renders stay queued.",file=sys.stderr,flush=True)
    folder=build/'studio-queue'
    folder.mkdir(exist_ok=True)
    end=time.monotonic()+timeout
    gate=folder/'gate.lock'
    record=dict(pid=os.getpid(),tool=label or Path(sys.argv[0]).name,
                resources=names,started=time.time(),state='waiting',profile=profile,cpu_only=cpu_only,desktop=desktop,solo=solo)
    with contextlib.ExitStack() as lease:
        with byte_lock(gate,10):
            ticket=folder/f'{time.monotonic_ns():021}-{uuid.uuid4().hex}.job'
            record['id']=ticket.stem
            ticket.write_text(json.dumps(record))
            lease.enter_context(byte_lock(ticket,0,16384))
        try:
            while True:
                with byte_lock(gate,10):
                    queue=jobs(folder)
                    enabled, parked = signalled(build,'allow'), signalled(build,'parked')
                    reason = block_reason(record, enabled, parked)
                    # A disabled camera must not block CPU builds behind it.
                    prior=[j for j in queue if j['id']<ticket.stem and set(names).intersection(j['resources'])
                           and (j['state']=='running' or not block_reason(j, enabled, parked))]
                    if not prior and not reason:
                        with contextlib.ExitStack() as locks:
                            try:
                                for name in names:
                                    locks.enter_context(byte_lock(build/name,0))
                            except TimeoutError:
                                pass
                            else:
                                if block_reason(record, signalled(build,'allow'), signalled(build,'parked')):
                                    continue
                                lease.enter_context(locks.pop_all())
                                record['state']='running'
                                # Do not truncate a locked file. The two state
                                # strings have the same length.
                                with ticket.open('r+b') as f:
                                    f.write(json.dumps(record).encode())
                                break
                if time.monotonic()>=end:
                    owner=reason or (prior[0]['tool'] if prior else 'an existing tool')
                    raise TimeoutError(f'{names} busy with {owner}')
                time.sleep(.5 if reason else .1)
            if private:
                from render_priority import private_device
                with private_device(build, solo=solo) as device:
                    yield device
            else:
                yield
        finally:
            with byte_lock(gate,10):
                lease.close()
                ticket.unlink(missing_ok=True)
            if GPU in names and label!="Prepare desktop game":
                schedule_restore(build)


def schedule_restore(build, *, after_upgrade=False):
    # Only restore a desktop that released a parked game for another job.
    # A live user window never writes this request. A private run cannot create it.
    if os.getenv('CYBRVYBE_DISABLE_STANDBY') or os.getenv('CYBRVYBE_LIVE_CHECK'):
        return
    if not after_upgrade and not (build/'restore-standby.request').is_file():
        return
    script=Path(__file__).resolve().with_name('publish_studio.py')
    if build.resolve() != script.parents[3]/'build-fast':
        return
    try:
        with (build/'publish-studio.log').open('a') as log:
            subprocess.Popen([sys.executable,script,'--restore-standby'],cwd=build.parent,
                             stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,
                             creationflags=subprocess.CREATE_NO_WINDOW)
    except OSError as e:
        print('Standby restore deferred',e,file=sys.stderr)


def exclusive(path,timeout=2400):
    if path.name in (GPU,PUBLISH):
        return reserve(path.parent,[path.name],timeout)
    return byte_lock(path,timeout)
