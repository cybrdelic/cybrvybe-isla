"""Share a completed Vulkan pipeline cache across matching local render jobs."""
import hashlib
import os
from pathlib import Path
import shutil
import struct

def signature(folder):
    files = sorted(p for p in folder.iterdir() if p.is_file() and p.suffix in
                   {'.comp','.glsl','.rgen','.rmiss','.rchit','.rahit','.vert','.frag'})
    return {p.name:hashlib.sha256(p.read_bytes()).digest() for p in files}

def header(blob):
    with blob.open('rb') as f:
        data = f.read(32)
    if len(data) == 32 and struct.unpack_from('<II',data) == (32,1):
        return data
    return None

def shader_key(folder):
    digest = hashlib.sha256()
    files = signature(folder)
    if not files:
        return None
    for name, value in files.items():
        digest.update(name.encode('utf8') + b'\0' + value)
    return digest.digest()

def private_pipeline_cache(build, folder, *, save=False):
    """Bounded per-shader donors. Private jobs never write the live shader tree."""
    donor = build.parent/'out/agents/last-pipelines.dat'
    blob = folder/'.cache/vulkan_pipelines.bin'
    if not blob.is_file() or blob.is_symlink():
        return False
    previous = blob.stat()
    identity = header(blob)
    if not identity:
        return False
    key = shader_key(folder)
    if not key:
        return False
    # Different lighting studies alternate in the queue. A single donor gets
    # evicted between two runs of the identical street, forcing a second compile.
    variant = donor.with_name('pipelines-'+key.hex()+'.dat')
    if not save:
        # Keep compatibility with already queued workers using the older name.
        for candidate in sorted((p for p in (variant,donor) if p.is_file() and not p.is_symlink()),
                                key=lambda p:p.stat().st_mtime_ns, reverse=True):
            with candidate.open('rb') as f:
                if f.read(len(key))==key and f.read(32)==identity:
                    donor=candidate
                    break
        else:
            return False
    else:
        donor=variant
    source, target = (blob, donor) if save else (donor, blob)
    stat = source.stat()
    size = stat.st_size - (0 if save else len(key))
    # A clean build of the current set can be much smaller than stale
    # generations combined. Key, driver UUID and recency establish identity.
    if (size < 33 or size > 192*1024**2 or
            (not save and stat.st_mtime_ns <= previous.st_mtime_ns) or
            shutil.disk_usage(folder).free < size + 128*1024**2):
        return False
    temp = target.with_suffix(f'.cache-{os.getpid()}.tmp')
    try:
        with source.open('rb') as src:
            if not save and (src.read(len(key)) != key or src.read(32) != identity):
                return False
            src.seek(0 if save else len(key))
            with temp.open('wb') as dest:
                if save:
                    dest.write(key)
                shutil.copyfileobj(src, dest, 1024**2)
        if (source.stat().st_mtime_ns != stat.st_mtime_ns or
                blob.stat().st_mtime_ns != previous.st_mtime_ns or shader_key(folder) != key or
                temp.stat().st_size != size + (len(key) if save else 0)):
            return False
        temp.replace(target)
        if save:
            # Keep up to four variants alongside the legacy donor. Only prune
            # files created by this code and named by their exact digest.
            owned=[p for p in donor.parent.glob('pipelines-*.dat')
                   if len(p.stem)==74 and all(c in '0123456789abcdef' for c in p.stem[10:])
                   and not p.is_symlink() and p.is_file()]
            for old in sorted(owned,key=lambda p:p.stat().st_mtime_ns,reverse=True)[4:]:
                with old.open('rb') as f:
                    matched=f.read(32).hex()==old.stem[10:]
                if matched:
                    old.unlink(missing_ok=True)
        print('Saved private pipeline cache' if save else 'Reused private pipeline cache', flush=True)
        return True
    finally:
        temp.unlink(missing_ok=True)

def seed(build):
    # The renderer replaces blobs atomically. Only import finished work from
    # our own render directories with identical sources and driver cache UUID.
    folder = build/'shaders'
    target = folder/'.cache/vulkan_pipelines.bin'
    if not target.is_file():
        return False
    if private_pipeline_cache(build, folder):
        return True
    previous = target.stat()
    identity = header(target)
    if identity is None:
        return False
    weather = build.parent/'renders/6570/weather'
    candidates = [build/'shader-check/shaders/.cache/vulkan_pipelines.bin']
    for pattern in ('*/shaders', '*/*/shaders', '*/*/*/shaders'):
        candidates.extend(p/'.cache/vulkan_pipelines.bin' for p in weather.glob(pattern))
    expected = signature(folder)
    if not expected:
        return False
    for blob in candidates:
        if not blob.is_file() or blob.is_symlink():
            continue
        st = blob.stat()
        if (st.st_mtime_ns <= previous.st_mtime_ns or st.st_size < previous.st_size
                or st.st_size > 192*1024**2 or header(blob) != identity):
            continue
        source = blob.parent.parent
        if signature(source) != expected or any((source/name).stat().st_mtime_ns > st.st_mtime_ns for name in expected):
            continue
        if shutil.disk_usage(build).free < st.st_size + 128*1024**2:
            continue
        temp = target.with_suffix(f'.seed-{os.getpid()}.tmp')
        try:
            shutil.copyfile(blob, temp)
            if (blob.stat().st_mtime_ns != st.st_mtime_ns or target.stat().st_mtime_ns != previous.st_mtime_ns
                    or temp.stat().st_size != st.st_size or header(temp) != identity or signature(folder) != expected):
                return False
            temp.replace(target)
            print('Reused matching local pipeline cache',source,flush=True)
            return True
        finally:
            temp.unlink(missing_ok=True)
    return False

def seed_street(build):
    # Studies freeze a street export with hard links. Never create an alias
    # across different input revisions. Pack writers replace files atomically.
    base = build.parent/'renders/6570'
    live = base/'growth/assets/isla_vista'
    name = 'block.gltf.authored.aether'
    target = live/name
    if target.exists() or (live/'.publishing').exists() or not (live/'block.gltf').is_file():
        return False
    import json
    scene = json.loads((live/'block.gltf').read_bytes())
    inputs = ['block.gltf']+[item['uri'] for key in ('buffers','images')
                             for item in scene.get(key,()) if 'uri' in item]
    if any(Path(p).anchor or '..' in Path(p).parts for p in inputs):
        return False
    for donor in (base/'weather').glob('*/*/assets/isla_vista/'+name):
        if donor.is_symlink() or not donor.is_file():
            continue
        stamp=donor.stat().st_mtime_ns
        if not all((donor.parent/p).is_file() and (live/p).samefile(donor.parent/p)
                   and (live/p).stat().st_mtime_ns <= stamp for p in inputs):
            continue
        if (live/'.publishing').exists():
            return False
        target.hardlink_to(donor)
        print('Reused identical cooked street',len(inputs),'matching input files',flush=True)
        return True
    return False
