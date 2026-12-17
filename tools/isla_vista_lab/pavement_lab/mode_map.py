"""Resample actual triangle fields onto a 5 mm inspection map for local HTML."""
from distress_modes import *
from numba import njit
from PIL import Image
@njit(cache=True)
def sample(x,y,f,values):
    img=np.zeros((540,740,values.shape[0]),np.float32)
    for i,j,k in f:
        ax=x[i];ay=y[i];bx=x[j]-ax;by=y[j]-ay;cx=x[k]-ax;cy=y[k]-ay
        det=bx*cy-by*cx
        if abs(det)<1e-9:continue
        for row in range(max(0,int(np.ceil(min(ay,y[j],y[k])))),min(540,int(np.floor(max(ay,y[j],y[k])))+1)):
            for col in range(max(0,int(np.ceil(min(ax,x[j],x[k])))),min(740,int(np.floor(max(ax,x[j],x[k])))+1)):
                u=((col-ax)*cy-(row-ay)*cx)/det
                v=((row-ay)*bx-(col-ax)*by)/det
                if u>=-1e-6 and v>=-1e-6 and u+v<=1.000001:
                    for q in range(values.shape[0]):
                        img[row,col,q]=values[q,i]*(1-u-v)+values[q,j]*u+values[q,k]*v
    return img
if __name__=='__main__':
    import base64,zlib
    src=np.load(base);x,y,z=src['p'].T
    for seed in [6570,6598]:
        a=prepare(seed)
        h=np.array([a[k][0] for k in names[:-1]]+[a['front'].clip(-.5,1.5),a['grain'],a['mask'],a['slope'],ramp((z+.032)/.012),z],'f')
        values=sample(x*200+369.5,-y*200-.5,src['f'],h)
        scales=np.array([100000]*7+[1000]*5+[100000])
        packed=np.rint(values*scales).astype('<i2')
        encoded=base64.b64encode(zlib.compress(packed.tobytes(),5)).decode('ascii')
        (out/f'grid-{seed}.js').write_text(f"grids[{seed}]='{encoded}';")
        print(seed,packed.shape,len(encoded))
