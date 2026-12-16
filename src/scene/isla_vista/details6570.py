"""Direct presentation of matched engine renders and sample counts, without grading."""
from pathlib import Path
import re,sys
src=Path(__file__).with_name('evidence6570.py').read_text('utf8')
exec(src.split('def read(')[0])
final='installed' if (lab/'fabric/installed/Grass.png').exists() else 'stage'
def shots(keys,versions):
 return [(label+'    /    '+title,'fabric/'+ver+'/'+key+'.png')for key,title in keys for ver,label in versions]
versions=[('old','Earlier'),(final,'Rebuilt')]
if 'check' in sys.argv:
 sheet('fabric/check','6570     /     First inspection','Fixed exposure and eye position for each pair.',shots([('Grass','Turf'),('Drip','Sill'),('Court','Court')],versions),2,720,405)
 raise SystemExit
sheet('fabric/grass','6570     /     18 cm above the lawn','The first two images are real-time. The two below are Cycles with denoising disabled. More samples reduce noise while the blade profiles stay fixed.',
 shots([('Grass','Cybrvybe')],versions)+[('Rebuilt    /    4 paths per pixel','after/Grass-4.png'),('Rebuilt    /    192 paths per pixel','after/Grass-192.png')],2,752,423)
sheet('fabric/fittings','6570     /     Construction details','Real-time hardware ray tracing at the same eye position and focal length in each row. Inspect the drip edge, reveal, rail joints and post feet.',
 shots([('Drip','Sill'),('Crown','Guard rail'),('Court','Porch')],versions),2,736,414)
sheet('fabric/oblique','6570     /     Directional light','The same 3D scene viewed with a lower western sun. The cameras are available in the Isla Vista preset list.',
 shots([('Court','Porch'),('Sash','Window'),('Crown','Rail'),('Grass','Lawn')],[('stage-west','Afternoon')]),2,752,423)
sheet('fabric/clay','6570     /     Geometry only','Cycles material override. Glass becomes opaque and all surface textures are removed.',
 [(k+'    /    Neutral clay','after/'+k+'-clay.png')for k in ('Court','Drip','Crown','Grass')],2,752,423)
sheet('fabric/studio','Studio     /     Scene switching','Presented frames captured by Studio in one session. The two scenes use separate assets.',[('6570 Del Playa','studio-6570.png'),('Sponza on return','studio-sponza-return.png')],2,736,552)
sheet('fabric/leaf','6570     /     What changes a blade of grass?','Same engine camera and daylight. Read across, then down. The bottom pair isolates thin-leaf shading on the rebuilt scene.',
 [('Earlier mesh and grade','fabric/old/Grass.png'),('Folded blades, original shading and grade','fabric/opaque/Grass.png'),('Folded blades, neutral grade and opaque shading','fabric/neutral/Grass.png'),('Folded blades, neutral grade and leaf transmission','fabric/installed/Grass.png')],2,752,423)
stats={}
for name in ['old','opaque','neutral','installed','repeat']:
 f=lab/'fabric'/name/'Grass.png'
 if not f.exists():continue
 q=np.asarray(Image.open(f).convert('RGB'),dtype=float)
 luma=q@np.array([.2126,.7152,.0722])
 stats[name]={k:dict(median=float(np.median(r)),below_10=float((r<10).mean()),p95=float(np.percentile(r,95)))for k,r in [('grass',luma[360:]),('hedge',luma[:170])]}
(lab/'fabric/levels.json').write_text(json.dumps(stats,indent=1))
timings={}
for name in ['old',final,'stage-west','repeat']:
 f=lab/'fabric'/name/'shots.log'
 if not f.exists():continue
 lines=f.read_text(errors='replace')
 timing=[float(x)for x in re.findall(r'GPU Frame: avg=([.0-9]+) ms',lines)]
 timings[name]={'gpu_ms':timing,'seconds_per_48_frames':[float(x)/1000 for x in re.findall('OK shot static frames=48 wall_ms=([0-9]+)',lines)]}
(lab/'fabric/performance.json').write_text(json.dumps(timings,indent=1))
print(timings)
