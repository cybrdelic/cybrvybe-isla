"""Prime the desktop variant outside interactive startup. Never open a second Studio."""
import os
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src/scene/isla_vista'))
import publish_studio as studio

def fresh(cache, inputs):
    if not cache.exists() or not cache.stat().st_size:
        return False
    stamp = cache.stat().st_mtime_ns
    return all(p.stat().st_mtime_ns <= stamp for p in inputs)

def prepare():
    variant = root/'renders/6570/growth'
    assets = variant/'assets/isla_vista'
    shaders = studio.BUILD/'shaders'
    scene = assets/'block.gltf.authored.aether'
    cache = shaders/'.cache/vulkan_pipelines.bin'
    with (studio.BUILD/'prepare-studio.log').open('a') as log:
        def run(arg):
            subprocess.run([studio.CLI,arg],cwd=variant,stdout=log,stderr=subprocess.STDOUT,check=True)
        inputs = [assets/'block.gltf',assets/'block.bin',*(assets/'maps').glob('*')]
        if not (assets/'.publishing').exists() and all(p.exists() for p in inputs):
            if not fresh(scene,inputs):
                run('--isla-cook')
            print('Street cache', 'ready' if fresh(scene,inputs) else 'not updated')
        if fresh(cache,(p for p in shaders.iterdir() if p.is_file())):
            print('Pipeline cache current')
        elif subprocess.run([studio.STUDIO,'--isla-status']).returncode==3:
            studio.prime_if_idle(3,studio.CLI)
        else:
            print('Active Studio owns GPU. Skipped background Vulkan work.')

if __name__=='__main__':
    with studio.exclusive(studio.BUILD/'publish-studio.lock'):
        prepare()
