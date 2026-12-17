"""Camera, UV and light controlled comparison, outside the playable scene."""
from sponza_probe import *
import subprocess as sp,shlex
def swap():
 t,m=parse(pack)
 dest=root/'renders/sponza-test/assets/isla_vista'
 dest.mkdir(parents=True,exist_ok=True)
 shutil.copytree(stage/'maps',dest/'maps',dirs_exist_ok=True)
 for f in ('block.bin','cameras.txt','interior.txt'):shutil.copyfile(stage/f,dest/f)
 g=json.loads((stage/'block.gltf').read_text())
 def add(im,label):
  uri='maps/probe_'+label+'.png'
  im.save(dest/uri,compress_level=1)
  g['images'].append(dict(uri=uri));g['textures'].append(dict(source=len(g['images'])-1))
  return dict(index=len(g['textures'])-1)
 for src,keys in [('ceiling_plaster_01',['Render / Tangerine']),('floor_01',['Cast 0','Cast 1','Cast 2','Cast 3']),('stone_trims_01',['Kerb']),('wood_01',['Honey cane','Split cane','Dark cane'])]:
  ref=m[src];a,n,r=[add(im,src+str(i)) for i,im in enumerate(channels(pack,t,ref))]
  for mat in g['materials']:
   if mat['name'] not in keys:continue
   p=mat['pbrMetallicRoughness']
   p.update(baseColorFactor=[*ref['rgb'],1],baseColorTexture=a,metallicRoughnessTexture=r,roughnessFactor=ref['rough'],metallicFactor=ref['metal'])
   mat['normalTexture']=dict(**n,scale=ref['strength'])
 (dest/'block.gltf').write_text(json.dumps(g,separators=(',',':')))
 print('Local material control ready',flush=True)
def run(stageName,low):
 cwd=root/'renders'/stageName if stageName!='installed' else root
 target=lab/'response';target.mkdir(exist_ok=True)
 tag=stageName+('-rake' if low else '-day')
 poses=[shlex.split(line)for line in (stage/'cameras.txt').read_text().splitlines()]
 def camera(i):
  _,*a=poses[i];return 'cam '+','.join(a[:3])+' '+','.join(a[3:6])+' '+a[6]
 commands=['scale 1']
 views={'wall':camera(4),'cane':camera(14),'walk':'cam 90.8,0.28,26.55 89.2,-0.37,24.575 39','porch':camera(13),'house':camera(2)}
 for key,cmd in views.items():
  commands+=[cmd,f'shot static 48 {(target/(tag+"-"+key+".png")).as_posix()}']
 args=[root/'build-fast/cybrvybe_engine.exe','--scene','isla-vista','--realtime','--daemon','--width','1280','--height','720','--dlss','rr']
 if low:args+=['--sun-dir','-0.845,0.498,0.195']
 log=target/(tag+'.log')
 with log.open('w')as f:sp.run(args,cwd=cwd,input='\n'.join(commands+['quit'])+'\n',text=True,stdout=f,stderr=sp.STDOUT,check=True)
 assert log.read_text(errors='replace').count('OK shot')==len(views)
 print(tag,flush=True)
for k in sys.argv[1:]:
 if k=='swap':swap()
 else:
  run(k,False);run(k,True)
