"""Submit offscreen views to a resident Studio. No process launch or GPU lease."""
import json
import math
from pathlib import Path
import re
import struct
import time
import uuid

SHARED = Path(__file__).resolve().parents[1]/'out/agents/.shared'


def host(session='desktop'):
    if session != 'desktop' and not re.fullmatch('[0-9a-f]{32}', session):
        raise ValueError('Invalid session ID')
    ready = SHARED/session/'ready'
    try:
        if time.time() - ready.stat().st_mtime > 30:
            return None
        epoch = ready.read_text().strip()
        if re.fullmatch(r'[0-9]+-[0-9]+', epoch) and (ready.parent/epoch).is_dir():
            return ready.parent/epoch
    except OSError:
        pass
    return None


def submit(folder, token, preset, samples, camera, digest, session='desktop', timeout=600):
    if not re.fullmatch('[0-9a-f]{32}', token) or not 1 <= samples <= 256 or preset < 0:
        raise ValueError('Use a valid preset and 1 to 256 samples')
    if camera is not None:
        if (len(camera) != 7 or not all(math.isfinite(f) and abs(f) <= 100000 for f in camera)
                or not 10 <= camera[-1] <= 300 or math.dist(camera[:3], camera[3:6]) < .12):
            raise ValueError('Expected position, look-at target and 10 to 300 mm focal length')
    jobs = host(session)
    if not jobs:
        raise RuntimeError('No shared Isla Vista renderer ready. The updated shortcut build must be running on the study. '
                           'Use --renderer private for an independent game check.')
    start = time.monotonic()
    base = jobs/token
    pending = base.with_suffix('.pending')
    request = base.with_suffix('.request')
    png = base.with_suffix('.png')
    error = base.with_suffix('.error')
    with pending.open('x') as stream:
        print(preset, samples, *(camera or []), file=stream)
    pending.replace(request)
    print('Shared renderer', jobs.name, token, flush=True)
    try:
        while not png.is_file():
            if error.is_file():
                raise RuntimeError(error.read_text())
            age = time.monotonic() - start
            if age > timeout:
                raise TimeoutError('Shared render timed out')
            try:
                current = (jobs.parent/'ready').read_text().strip()
            except PermissionError:
                current = jobs.name
            except FileNotFoundError:
                current = None
            if current != jobs.name:
                raise RuntimeError('Studio closed or changed scene or shader generation')
            time.sleep(.1)
        with png.open('rb') as stream:
            header = stream.read(24)
        if header[:8] != b'\x89PNG\r\n\x1a\n' or header[12:24] != b'IHDR' + struct.pack('>II', 768, 576):
            raise RuntimeError('Invalid shared render')
        shot = folder/'frame.png'
        png.replace(shot)
        result = dict(session=token, renderer='shared', host=jobs.name, pid=int(jobs.name.split('-')[0]),
                      mode='reference', preset=preset, camera=camera, samples=samples,
                      seconds=round(time.monotonic()-start, 3), frame=digest(shot))
        (folder/'result.json').write_text(json.dumps(result, indent=2))
        print('PASS', folder.name, result['seconds'], 's', shot, flush=True)
        return folder
    finally:
        for item in (request, error, png):
            item.unlink(missing_ok=True)

