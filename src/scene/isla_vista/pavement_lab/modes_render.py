"""Queued private Cycles renders. An empty case list imports the existing light rig only."""
from pathlib import Path
import sys,time,subprocess,json
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here))
out=here.parents[3]/'renders/6570/growth/road-modes'
def run():
    from distress_modes import base,prepare,evaluate,preset,names
    from studio_queue import reserve,GPU
    import numpy as np
    keys=sys.argv[1:] or ['original',*names,'light','mixed','heavy','other']
    src=dict(np.load(base))
    data=prepare(6570)
    for k in keys:
        if k=='custom':
            assert (out/'custom.npz').exists()
            continue
        m=evaluate(src,prepare(6598) if k=='other' else data,preset(k))
        np.savez(out/(k+'.npz'),height=m['p'][:,2],rgb=m['rgb'].astype('f'))
    log=out/('run-'+keys[0]+'.log')
    exe=Path('C:/Program Files/Blender Foundation/Blender 4.5/blender.exe')
    from render_priority import run_render
    with reserve(here.parents[3]/'build-fast',[GPU],label='Del Playa distress modes',private=True) as device:
        with log.open('w') as f:
            rc=run_render(device,[exe,'--background','--factory-startup','-t','5','--python-exit-code','11','--python',__file__,'--','mode',*keys],commands='',log=f,timeout=1600)
    lines=log.read_text(errors='replace').splitlines()
    print(*[l for l in lines if l.startswith(('DEVICE','CAPTURE'))][-36:],sep='\n')
    if rc:print(*lines[-9:],sep='\n');raise SystemExit(rc)
if '--' not in sys.argv:
    run()
else:
    import bpy,numpy as np
    tail=sys.argv.index('--')+2
    cases=sys.argv[tail:];sys.argv=sys.argv[:tail]
    import importlib.util
    spec=importlib.util.spec_from_file_location('del_playa_lighting',here/'cycles.py')
    rig=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rig)
    rig.dest=out;scene=rig.scene
    scene.render.resolution_x=1296;scene.render.resolution_y=864
    scene.cycles.samples=24
    o=rig.mesh('asphalt',rig.root/'baseline.npz')
    p=np.load(rig.root/'baseline.npz')['p']
    def wide():rig.pose((.12,-3.28,2.52),(0,-1.14,-.015),43)
    def edge():rig.pose((1.28,-.945,.41),(.02,-.22,-.008),40)
    def reverse():rig.pose((-1.35,-.48,.31),(-.09,-.25,-.01),48)
    for case in cases:
        with np.load(out/(case+'.npz')) as data:
            p[:,2]=data['height'] if 'height' in data else data['p'][:,2]
            o.data.vertices.foreach_set('co',p.ravel())
            o.data.attributes['tint'].data.foreach_set('vector',np.ascontiguousarray(data['rgb'],'f').ravel())
            o.data.update()
        wide();rig.shoot(case)
        if case in ('original','joint','settle','heave','ravel','light','mixed','heavy','other','custom'):
            edge();rig.shoot(case+'-edge')
        if case in ('original','heavy','heave','custom'):
            reverse();rig.shoot(case+'-reverse')
            if case=='original':rig.shoot(case+'-repeat')
            else:
                mat=bpy.data.materials.new('Clay');mat.use_nodes=True
                mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(.14,.14,.14,1.)
                scene.view_layers[0].material_override=mat
                edge();rig.shoot(case+'-relief')
                wide();rig.shoot(case+'-clay')
                scene.view_layers[0].material_override=None
        if case in ('potholes','rut','fatigue','heavy','original','other','custom'):
            rig.pose((.81,-2.78,.78),(.02,-1.68,-.02),38)
            rig.shoot(case+'-lane')
        if case=='heavy':
            scene.cycles.samples=72;wide();rig.shoot('reference');scene.cycles.samples=24
