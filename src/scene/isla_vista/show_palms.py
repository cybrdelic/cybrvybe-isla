from pathlib import Path
import sys
exec(Path(__file__).with_name('evidence6570.py').read_text('utf8').split('def read(')[0])
titles=dict(Bark='West trunk',Scars='Scar and fiber detail',Collar='Leaf sheaths',Canopy='Below the crown',Path='West path',Twin='Court pair',Grove='Street view')
def pair(keys,versions):
 return [(titles[k]+'    /    '+label,'palms/'+path+'/'+k+'.png')for k in keys for label,path in versions]
versions=[('Earlier','earlier'),('Rebuilt','updated')]
titles.update(Roots='West root zone',Grade='Lawn and stem')
sheet('palms/roots','6570     /     Where the palm meets the lawn','Fixed cameras. Local root growth and soil lift are modeled estimates.',pair(['Roots','Grade'],[('Earlier','grade-before'),('Rebuilt','updated')]),2,720,405)
sheet('palms/trunk','6570     /     Trunk and crownshaft','Fixed focal length and eye position in each row. Cybrvybe real-time renders. From eye level to the transition into the fronds.',pair(['Bark','Scars','Collar'],versions),2,720,405)
sheet('palms/crown','6570     /     Growth and silhouette','The main palm, younger court pair and west path palm. Same sun direction, sky and exposure in each pair.',pair(['Canopy','Twin','Path'],versions),2,720,405)
sheet('palms/street','6570     /     Four palms at street level','The original planting positions are preserved. Lower sun in the last frame.',pair(['Grove'],versions+[('Western light','sunset')]),1,800,450)
sheet('palms/raking','6570     /     Surface response','The same surfaces under afternoon light. Separate folded leaflets, drying margins, leaf scars and crown tissue.',pair(['Bark','Collar','Canopy','Grove'],[('Western light','sunset')]),2,736,414)
if 'proof' in sys.argv:
 sheet('palms/contact','6570     /     Root emergence','Top row compares two growth models in Cybrvybe. Below, the revised mesh in the isolated 6570 lot in Cycles.',[('Higher initiation zone','palms/roots-high.png'),('Lower initiation zone','palms/updated/Roots.png'),('Clay, 16 spp','palms/Roots-clay.png'),('Cycles, 64 spp','palms/Roots-cycles.png')],2,720,405)
 sheet('palms/geometry','6570     /     Geometry and materials','Neutral Cycles material override beside the shaded model. Both views use the same meshes. The bump and color maps are absent on the left.',[(titles[k]+'    /    '+label,'palms/'+k+'-'+suffix+'.png')for k in ['Bark','Collar','Grove']for label,suffix in [('Clay','clay'),('Cycles, 64 spp','cycles')]],2,720,405)
 sheet('palms/branches','6570     /     Untextured inspection','Underside and twin palm study in Cycles.',[('Underside','palms/Canopy-clay.png'),('Court pair','palms/Twin-clay.png')],2,736,414)
