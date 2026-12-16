"""Build the reader after Cycles has finished. No viewport access."""
from distress_modes import *
from PIL import Image,ImageDraw,ImageFont,ImageOps
import re,shutil,zipfile
def font(size):return ImageFont.truetype('segoeuib.ttf',size)
def im(key):return Image.open(out/f'mode-{key}.png').convert('RGB')
def sheet(file,items,rows):
    w=742;h=337 if rows==4 else 434
    board=Image.new('RGB',(1508,(h+43)*rows+12),'#11191b')
    draw=ImageDraw.Draw(board)
    for i,(k,label,crop) in enumerate(items):
        x=8+750*(i%2);y=6+(i//2)*(h+43)
        a=im(k)
        if crop:a=a.crop(crop)
        draw.text((x+4,y+1),label,font=font(22),fill='#eec684' if i%2 else '#f2f3ec')
        board.paste(ImageOps.fit(a,(w,h),method=Image.Resampling.LANCZOS),(x,y+37))
    board.save(out/(file+'.jpg'),quality=94,subsampling=0)
def build():
    log=(out/'run-original.log').read_text(errors='replace')
    timings={k:float(v) for k,v in re.findall('CAPTURE ([-a-z]+) ([0-9.]+)',log)}
    assert len(timings)==37,len(timings)
    for k in timings:
        a=im(k);assert a.size==(1296,864)
        a.save(out/f'mode-{k}.jpg',quality=94,subsampling=0)
    edge=(234,207,1296,804)
    reverse=(106,216,1192,820)
    lane=(0,130,1296,845)
    sheet('Types',[
        ('joint-edge','Gutter joint opening',edge),('settle-edge','Settlement beside the gutter',edge),
        ('heave-reverse','Uplift from below',reverse),('ravel-edge','Raveling · surface grains coming loose',edge),
        ('rut-lane','Wheel ruts',lane),('transverse','Cross-lane crack',(490,92,1090,669)),
        ('fatigue-lane','Connected wheel-path cracks',lane),('potholes-lane','Multiple potholes',lane)],4)
    sheet('Progression',[(k,v,None) for k,v in [('original','Existing road'),('light','Light additional damage'),('mixed','Moderate additional damage'),('heavy','Severe additional damage'),('heavy-lane','Severe · pattern A'),('other-lane','Severe · pattern B')]],3)
    sheet('Edge',[(k+'-edge',v,edge) for k,v in [('original','Existing road'),('joint','Gutter joint opening'),('settle','Edge settlement'),('heave','Local uplift'),('heavy','Combined deterioration · no uplift'),('other','Same settings · different ground pattern')]],3)
    sheet('Shape',[(k,v,c) for k,v,c in [('heavy-edge','Gutter · material',edge),('heavy-relief','Gutter · geometry',edge),('heave-edge','Uplift · material',edge),('heave-relief','Uplift · geometry',edge),('heavy','Road · material',None),('heavy-clay','Road · geometry',None)]],3)
    sheet('Lane',[('original-lane','Existing Isla Vista road',None),('fatigue-lane','Added fatigue cracking',None),('heavy-lane','Combined damage · pattern A',None),('other-lane','Combined damage · pattern B',None)],2)
    def diff(k,l):return round(float(np.mean(np.abs(np.asarray(im(k),float)-np.asarray(im(l),float)))),4)
    stats=dict(seconds=timings,device=next(s for s in log.splitlines() if s.startswith('DEVICE')),repeat=diff('original-reverse','original-repeat'),highSample=diff('heavy','reference'))
    (out/'timing.json').write_text(json.dumps(stats,indent=2))
    shutil.copyfile(here/'Road.html',out/'Road.html')
    print(len(timings),stats['device'],timings['original'],stats['repeat'],stats['highSample'])
    src=dict(np.load(base));data=prepare(6570)
    for k in ['original',*names,'light','mixed','heavy','other']:
        actual=np.load(out/(k+'.npz'))
        candidate=evaluate(src,data if k!='other' else prepare(6598),preset(k))
        assert np.array_equal(actual['height'],candidate['p'][:,2]) and np.array_equal(actual['rgb'],candidate['rgb']),(k, 'stale input')
        assert (out/(k+'.npz')).stat().st_mtime_ns<(out/f'mode-{k}.png').stat().st_mtime_ns
    print('All mesh inputs match')
def pack():
    files=[q for q in out.iterdir() if q.suffix in ('.js','.jpg','.html','.md','.json')]
    with zipfile.ZipFile(out/'Road.zip','w',zipfile.ZIP_DEFLATED,compresslevel=2) as z:
        for q in files:z.write(q,q.name)
    with zipfile.ZipFile(out/'Road.zip') as z:assert z.testzip() is None
    print(len(files),(out/'Road.zip').stat().st_size)
if __name__=='__main__':pack() if '--pack' in sys.argv else build()
