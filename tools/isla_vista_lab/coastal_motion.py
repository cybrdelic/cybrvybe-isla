"""Look at the same parcel of cloud by following the mean wind."""
from cloud_check import Image,ImageDraw,ImageFont,column,d,lab,np
out=lab/'light'
im=Image.new('RGB',(1504,482),'#101c22')
draw=ImageDraw.Draw(im)
def text(x,y,s,size=20,color='#b7ccce'):
    draw.text((x,y),s,font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',size),fill=color)
text(21,12,'How a cloud shadow evolves as it moves',28,'#fff1d9')
text(22,60,'Calculated sunlight through the same 144 × 112 m patch, following the wind at 3.6 m/s. Gold shows more direct light.')
x,z=np.meshgrid(np.arange(-36,37)*2,np.arange(-28,29)*2)
p=np.stack([90+x,16+z],axis=-1).reshape(-1,1,2)
for i,sec in enumerate([0,30,60,90]):
    a=p+np.array([2.88,-2.16])*sec
    # Holding q fixed removes simple translation from the comparison.
    v=np.concatenate([column(np.full(len(chunk),sec),.53,d,origin=chunk,evolve=True) for chunk in np.array_split(a,6)])
    if i==0: initial=v
    delta=np.abs(v-initial).mean()
    tile=np.array([20,34,51])+(np.array([254,225,162])-[20,34,51])*v.reshape(x.shape)[...,None]
    im.paste(Image.fromarray(np.uint8(np.rint(tile))).resize((358,280),Image.Resampling.BILINEAR),(21+368*i,117))
    text(21+368*i,408,f'{sec} s   ·   {3.6*sec:.0f} m traveled',20,'#fff1d9')
    text(21+368*i,439,f'{delta*100:.1f} points mean change from start',17)
    print(sec,round(delta,5),flush=True)
im.save(out/'motion.png')
