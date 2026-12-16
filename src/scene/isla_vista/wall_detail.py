"""Diagnostic longitudinal tooling and cross-sections, geometry only."""
from growth import lab
from PIL import Image,ImageDraw,ImageFont
import numpy as np
from pathlib import Path
from profile6570 import source,get,local
import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.collections import LineCollection
names=['G | Tooled panels','G | Paving edge returns','6570 / custom masonry.002','G | Driveway entries','G | Rolled gutter and returns','6570 / Capped garden wall','G | Tooled perimeter']
def cut(ax,folder,station,title):
    g,read=get(folder)
    for node in g['nodes']:
        if node['name'] not in names:continue
        for pr in g['meshes'][node['mesh']]['primitives']:
            pos=local(node,read(pr['attributes']['POSITION']))
            f=read(pr['indices']).reshape(-1,3)
            signs=pos[:,0]<station
            mask=signs[f].sum(1)
            tri=pos[f[(mask>0)&(mask<3)]]
            if not len(tri):continue
            side=tri[:,:,0]<station
            pairs=side!=np.roll(side,-1,axis=1)
            a,b=tri[pairs],np.roll(tri,-1,axis=1)[pairs]
            section=(a+(b-a)*((station-a[:,0])/(b[:,0]-a[:,0]))[:,None])[:,1:].reshape(-1,2,2)
            section[:,:,0]+=8.579+.17665*station
            color='#af572a' if 'wall' in node['name'] else '#174d54'
            if folder==source and 'custom' in node['name']:color='#d42523'
            ax.add_collection(LineCollection(section,colors=color,linewidths=1.6))
    ax.set_xlim(-.65,3.65);ax.set_ylim(-.54,.21);ax.set_aspect('equal')
    ax.set_title(title,loc='left',weight='bold');ax.grid(alpha=.16)
    ax.set_ylabel('Height (m)')
fig,axes=plt.subplots(2,1,figsize=(12.5,6.1),layout='constrained')
cut(axes[0],source,13.72,'Original   /   second concrete surface shown in red')
cut(axes[1],lab/'assets/isla_vista',13.72,'Rebuilt   /   formed curb, continuous walk, rendered wall')
axes[1].set_xlabel('Across sidewalk from curb (m)')
fig.suptitle('6570   /   Vertical section at local station 13.72 m',weight='bold',fontsize=16)
fig.savefig(lab/'Section.png',dpi=115)
print('Wrote Section.png')
