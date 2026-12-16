"""Check the publisher's warm-up decisions without modifying the live session."""
import os
import struct
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src/scene/isla_vista'))
import publish_studio as publisher
from pipeline_seed import seed, private_pipeline_cache

def verify(folder):
    gib = 1024**3
    resources = publisher.publication_resources
    both = [publisher.PUBLISH, publisher.GPU]
    assert resources([], (16*gib, 8*gib)) == both
    assert resources(['--keep-window'], (32*gib, 2*gib)) == both
    assert resources([], (32*gib, 8*gib)) == [publisher.PUBLISH]
    assert resources(['--check-shaders'], (16*gib, 2*gib)) == [publisher.PUBLISH]
    assert resources(['--shaders'], None) == both
    shaders = folder / 'shaders'
    cache = shaders / '.cache/vulkan_pipelines.bin'
    cache.parent.mkdir(parents=True)
    (shaders / 'common.glsl').write_text('test')
    cache.write_bytes(b'warm')
    with patch.object(publisher, 'BUILD', folder), patch.object(publisher, 'LOG', folder/'log'), \
         patch.object(publisher.subprocess, 'run') as run, \
         patch.object(publisher,'signalled',return_value=False) as allow, \
         patch('studio_queue.signalled',return_value=True):
        def trial(status, expected, **kwargs):
            run.reset_mock()
            run.return_value.returncode = status
            publisher.prime_pipelines(status, publisher.CLI, **kwargs)
            assert sum(c.args[0][-1] == '--isla-prime' for c in run.call_args_list) == expected
        trial(0, 0, changing_host=True, shader_edit=True)
        trial(3, 0, shader_edit=True)
        allow.return_value=True
        trial(0, 0, changing_host=True)
        trial(0, 0, shader_edit=True)
        trial(0, 1, changing_host=True, shader_edit=True)
        trial(3, 0)
        with publisher.exclusive(folder/'frontage-gpu.lock'):
            trial(0, 0, changing_host=True, shader_edit=True)
            trial(0, 1, changing_host=True, shader_edit=True, gpu_reserved=True)
        cache.write_bytes(b'')
        trial(3, 1)
        with cache.open('wb') as f:
            f.truncate(96*1024*1024+1)
        trial(3, 1)
        assert run.call_args.kwargs['env']['CYBRVYBE_FRESH_PIPELINES']=='1'
    print('PASS memory-aware scheduling and Vulkan warm-up cases')

def verify_handoff(build):
    import json
    host=build/'candidate.exe'
    host.write_bytes(b'candidate')
    fingerprint=publisher.digest(host)
    (build/'published-studio.json').write_text(json.dumps({'installed':{host.name:fingerprint}}))
    with patch.object(publisher,'BUILD',build),patch.object(publisher,'STUDIO',host), \
         patch.object(publisher,'schedule_restore') as restore,patch.object(publisher.subprocess,'run') as run:
        try:
            publisher.handoff_installed('outdated')
        except RuntimeError:
            pass
        else:
            raise AssertionError('Stale publish was allowed')
        run.assert_not_called()
        run.return_value.returncode=3
        publisher.handoff_installed(fingerprint)
        restore.assert_not_called()
        run.return_value.returncode=0
        publisher.handoff_installed(fingerprint)
        assert run.call_args.args[0][-1]=='--isla-upgrade'
        restore.assert_called_once_with(build,after_upgrade=True)
    print('PASS stale build, no host and deferred verified handoff')

def verify_game(build):
    growth=build/'renders/6570/growth'
    (growth/'assets/isla_vista').mkdir(parents=True)
    (growth/'assets/isla_vista/block.gltf').touch()
    with patch.object(publisher, 'BUILD', build), patch.object(publisher,'ROOT',build), \
         patch.object(publisher.subprocess,'Popen') as launch, \
         patch.object(publisher.subprocess,'run') as check, patch.dict(os.environ):
        os.environ.pop('CYBRVYBE_LIVE_CHECK',None)
        os.environ.pop('CYBRVYBE_DISABLE_STANDBY',None)
        check.return_value.returncode=0
        publisher.prepare_game()
        launch.assert_not_called()
        check.return_value.returncode=3
        launch.return_value.poll.return_value=0
        publisher.prepare_game()
        launch.assert_called_once()
        assert launch.call_args.kwargs['cwd']==growth
        assert {'--isla-ready','--isla-avatar','32','1280','960'} <= set(launch.call_args.args[0])
        os.environ['CYBRVYBE_DISABLE_STANDBY']='1'
        publisher.prepare_game()
        launch.assert_called_once()
    print('PASS keep active session, prepare idle Play, disable standby')

def verify_restore(build):
    marker=build/'restore-standby.request'
    with patch.object(publisher,'BUILD',build), patch.object(publisher.time,'sleep'), \
         patch.object(publisher,'prepare_game') as prepare, patch.object(publisher,'queue_status') as queue, \
         patch.object(publisher.subprocess,'run') as check:
        publisher.restore_standby()
        prepare.assert_not_called()
        marker.touch()
        queue.return_value=[{'resources':[publisher.GPU]}]
        publisher.restore_standby()
        assert marker.exists()
        prepare.assert_not_called()
        queue.return_value=[]
        check.return_value.returncode=0
        publisher.restore_standby()
        assert not marker.exists()
        prepare.assert_called_once()
        marker.touch()
        os.utime(marker,(1,1))
        publisher.restore_standby()
        assert not marker.exists()
        prepare.assert_called_once()
    print('PASS no request, busy GPU, restore once, expired request')

def verify_private_cache(work):
    build = work/'build'
    private = work/'private'
    live = build/'shaders'
    (work/'out/agents').mkdir(parents=True)
    name = '.cache/vulkan_pipelines.bin'
    identity = struct.pack("<IIII16s",32,1,123,456,b"device-A")
    for folder in (private, live):
        (folder/'.cache').mkdir(parents=True)
        (folder/'main.rgen').write_text('same')
        (folder/name).write_bytes(identity+b'old')
        os.utime(folder/name,(100,100))
    (private/name).write_bytes(identity+b'compiled')
    assert private_pipeline_cache(build,private,save=True)
    (private/'main.rgen').write_text('variant')
    assert private_pipeline_cache(build,private,save=True)
    (live/'main.rgen').write_text('different')
    assert not seed(build)
    (live/'main.rgen').write_text('same')
    (live/name).write_bytes(identity[:-1]+b'Bbad')
    os.utime(live/name,(100,100))
    assert not seed(build)
    (live/name).write_bytes(identity+b'old')
    os.utime(live/name,(100,100))
    assert seed(build) and (live/name).read_bytes()==identity+b'compiled'
    assert not seed(build)
    print('PASS private cache, mismatched source and driver, reuse only once')

def verify_seed(build):
    target = build/'shaders/.cache/vulkan_pipelines.bin'
    donor = build/'shader-check/shaders/.cache/vulkan_pipelines.bin'
    donor.parent.mkdir(parents=True)
    identity = struct.pack("<IIII16s",32,1,123,456,b"device-A")
    target.write_bytes(identity+b"old")
    os.utime(target,(100,100))
    source=donor.parent.parent/'common.glsl'
    source.write_text('different')
    donor.write_bytes(identity+b"new")
    assert not seed(build) and target.read_bytes()==identity+b"old"
    source.write_text('test')
    donor.write_bytes(identity[:-1]+b"Bnew")
    assert not seed(build) and target.read_bytes()==identity+b"old"
    donor.write_bytes(identity+b"new")
    os.utime(donor,(99,99))
    assert not seed(build)
    donor.write_bytes(identity+b"new")
    assert seed(build) and target.read_bytes()==identity+b"new"
    assert not seed(build)
    print('PASS shader mismatch, driver mismatch, stale, compatible and repeated seed')

if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as tmp:
        verify(Path(tmp))
        verify_seed(Path(tmp))
        verify_private_cache(Path(tmp)/'agent-test')
        verify_handoff(Path(tmp))
        verify_game(Path(tmp))
        verify_restore(Path(tmp))
