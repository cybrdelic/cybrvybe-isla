"""Generate a small repeatable comparison for the west specimen."""
from pathlib import Path
import json,numpy as np,matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image,ImageDraw,ImageFont
p=Path(__file__).resolve().parents[3]/'renders/6570/growth'
m=np.load(p/'tree70.npz');blank=np.load(p/'control.npz')
plt.rcParams.update({'font.size':11,'text.color':'#18272c','axes.labelcolor':'#2e4347','axes.edgecolor':'#8b9a9e','axes.titleweight':'bold'})
fig,ax=plt.subplots(2,2,figsize=(12.6,8.8),layout='constrained')
g=ax[0,0]
g.plot(m['history'][:,0],color='#1b7168',lw=2)
shed=m['shed'];sel=shed>=0
g.scatter(shed[sel],m['events'][sel,2],s=16,color='#b54931')
g.set(title='Growth of the bud and exposed scars',ylabel='Height above soil (m)',xlabel='Simulation week')
g.legend(['Growing tip','Leaf base at detachment'],frameon=False)
g=ax[0,1]
for tag,c in [('weightless','#978773'),('tree70','#1b7168'),('wind','#c15a32')]:
 d=np.load(p/(tag+'.npz'))
 line=d['lines'][8]
 g.plot(line[:,0],line[:,2],color=c,lw=2.5)
g.legend(['Gravity off','Still air','5 m/s crosswind'],frameon=False,loc='best')
g.set(title='One frond under three loads',ylabel='Height (m)',xlabel='Horizontal position (m)')
for a,data,title,cmap,unit in [(ax[1,0],m['lift']*1000,'Ground lift from root growth','viridis','mm'),(ax[1,1],(m['grass']-blank['grass'])*100,'Grass response to palm water uptake','RdBu','Index change × 100')]:
 a.set_title(title)
 cfg={} if cmap=='viridis' else dict(vmin=-50,vmax=0,cmap='magma_r')
 if 'cmap' in cfg:cmap=cfg.pop('cmap')
 i=a.imshow(data.T,extent=(-1.07,1.07,-1.07,1.07),origin='lower',cmap=cmap,**cfg)
 a.set(xlabel='Local east (m)',ylabel='Local north (m)')
 fig.colorbar(i,ax=a,label=unit,shrink=.9)
fig.suptitle('6570   /   West palm      •      Model results, uncalibrated',fontsize=18,fontweight='bold')
fig.savefig(p/'mechanics.png',dpi=113)
plt.close(fig)
from growth import canopy
fig,ax=plt.subplots(1,2,figsize=(12.8,5.4),layout='constrained')
models=dict(m)
for scale,color in ((.8,'#ad502e'),(1.,'#15746b'),(1.25,'#365989')):
 state=canopy(models,len(m['history']),stiffness=scale)
 lines=state['lines']
 xyz=lines[8]
 s=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(xyz,axis=0),axis=1))]
 ax[0].plot((s[1:]+s[:-1])/2,state['EI'][8]*scale,lw=2.5,color=color,label=f'{scale:g} × rigidity')
 ax[1].plot(np.linalg.norm(xyz[:,:2]-xyz[0,:2],axis=1),xyz[:,2],color=color,lw=2.5,label=f"{scale:g} ×   /   {lines[:,-1,2].mean():.2f} m mean tip height")
 ax[1].scatter(np.linalg.norm(xyz[-1,:2]-xyz[0,:2]),xyz[-1,2],s=42,color=color)
ax[0].set(title='Bending rigidity along the frond',xlabel='Arc length (m)',ylabel='EI (N m²)')
ax[1].set(title='Equilibrium of the same frond',xlabel='Horizontal distance from insertion (m)',ylabel='Height above soil (m)')
for a in ax:
 a.legend(frameon=False,fontsize=10)
 a.grid(alpha=.21)
fig.suptitle('West palm    /    Fixed growth history and gravity, still air',fontsize=16,fontweight='bold')
fig.savefig(p/'Bending.png',dpi=110)
plt.close(fig)
def montage(label,caption,pairs):
 w=720;h=480;stride=h+43
 canvas=Image.new('RGB',(1500,100+stride*len(pairs)),'#101c20');draw=ImageDraw.Draw(canvas)
 def text(x,y,t,n):draw.text((x,y),t,font=ImageFont.truetype('segoeuib.ttf',n),fill='#e5efed')
 text(20,13,'6570    /    '+label,30);text(20,59,caption,17)
 for j,row in enumerate(pairs):
  for i,(k,name) in enumerate(row):
   pic=Image.open(p/(k+'.png')).convert('RGB')
   x=20+i*740;y=96+j*stride;canvas.paste(pic.resize((w,h),Image.Resampling.LANCZOS),(x,y));text(x,y+h+4,name,18)
 canvas.save(p/(label+'.jpg'),quality=94)
 canvas.thumbnail((900,900));canvas.save(p/(label+'-sm.jpeg'),quality=87)
if (p/'unwrapped/plates.png').exists():
 montage('Fringes','The original leaf bases remain intact. The added strands follow the lateral margins and torn ends.',[[('retained/plates','Original dry leaf bases'),('plates','Exposed vascular bundles and surviving sheath')],[('plates-clay','Geometry only'),('oblique-clay','Geometry only   /   second angle')]])
if (p/'unwrapped/plates.png').exists():
 montage('Sheath','Same trunk and camera. The gray override removes color, roughness and normal textures.',[[('unwrapped/plates','Earlier   /   exposed gaps'),('plates','Added sheath and connecting fibers')],[('oblique-clay','Side view   /   geometry alone'),('oblique','Side view   /   shaded')],[('unwrapped/column','Earlier   /   trunk'),('column','Updated   /   trunk')]])
if (p/'retained/plates.png').exists():
 montage('Palm surface','Growth study   /   Leaf bases follow their original insertion sites. Gray views show geometry alone.',[[('smooth','Earlier cortex'),('retained/plates','Retained leaf bases')],[('retained/oblique-clay','Rim and splits   /   geometry'),('retained/oblique','Rim and splits   /   shaded')],[('retained/column-clay','Lower stem   /   geometry'),('retained/column','Lower stem   /   shaded')]])
if (p/'tree70.png').exists():
 montage('Crown','Same camera and lighting. Two stages of development, followed by a matched load test in Cycles.',[[('young','Week 89'),('mid','Week 131')],[('tree70','Week 183   /   Still air'),('wind','Week 183   /   5 m per second')]])
if (p/'grade.png').exists():
 montage('Tissue','The untextured view removes pigment and normal maps. The roots are shown with soil hidden.',[[('scar-clay','Stem   /   geometry'),('scar','Stem   /   surface response')],[('release-clay','Crownshaft   /   geometry'),('release','Crownshaft   /   surface response')],[('roots-clay','Root field   /   second angle'),('rhizosphere','Root field   /   soil hidden')]])
if all((p/(nm+'.png')).exists() and (p/(nm+'.png')).stat().st_mtime>(p/'tree70-mesh.npz').stat().st_mtime for nm in ['fibers','fibers-clay','rhizosphere','scar']) and (p/'before-stiffness/scar.png').exists():
 montage('Stiffness','Cycles   /   West palm. Inferred material properties. Soil hidden in the last row.',[[('before-stiffness/scar','Earlier stem'),('scar','Elastic cortex and released leaf bases')],[('fibers-clay','Exposed fibers   /   geometry'),('fibers','Exposed fibers   /   shaded')],[('before-stiffness/rhizosphere','Earlier roots'),('rhizosphere','Bending resistance and lateral growth')]])
if all((p/(nm+'-site.png')).exists() and (p/(nm+'-site.png')).stat().st_mtime>(p/'tree70-mesh.npz').stat().st_mtime for nm in ('Grove','Bark','Roots')):
 import os
 exec(Path(__file__).with_name('evidence6570.py').read_text().split('def read(')[0])
 sheet('growth/Site','6570     /     Growth model in Cybrvybe','Same sun, lens and location in each row. The right side uses the baked results of four independent growth runs.',[(title+'   /   '+label,folder+k+end+'.png')for k,title in [('Grove','Street'),('Bark','Leaf scars'),('Roots','Soil contact')]for label,folder,end in [('Earlier','palms/updated/',''),('Growth model','growth/','-site')]],2,720,405)
 for file in ('Site.jpg','mechanics.png','Crown.jpg','Tissue.jpg'):
  im=Image.open(p/file);im.thumbnail((1000,1000));im.convert('RGB').save(p/(file.split('.')[0]+'-sm.jpeg'),quality=89)
if (p/'walk-site.png').exists():
 def pairsheet(label,rows):
  canvas=Image.new('RGB',(1500,72+475*len(rows)),'#101c20')
  draw=ImageDraw.Draw(canvas)
  draw.text((18,13),'6570    /    '+label,font=ImageFont.truetype('segoeuib.ttf',29),fill='#f7f6ef')
  for row,panels in enumerate(rows):
   for col,(file,title) in enumerate(panels):
    frame=Image.open(p/(file+'.png')).convert('RGB')
    frame.thumbnail((720,405),Image.Resampling.LANCZOS)
    x,y=20+col*740,66+475*row
    canvas.paste(frame,(x,y))
    draw.text((x,y+413),title,font=ImageFont.truetype('segoeuib.ttf',19),fill='#f7f6ef')
  canvas.save(p/(label+'.jpg'),quality=95)
 pairsheet('Fronds',[ [('retained/'+name+'-site','Earlier   /   '+name),(name+'-site','Developed leaflets   /   '+name)] for name in ['Canopy','Grove']])
 pairsheet('Frontage',[[('walk-site','Street level'),('join-site','Paving joints')],[('plaster-site','Float marks and splash wear'),('gutter-site','Gutter and rolled curb')]])
print('Saved evidence',p)
