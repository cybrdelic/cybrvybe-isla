"""Matched in-engine pairs, with both prior and revised versions in one folder."""
from avenue_gallery import *
import shutil,os
variant=os.environ.get('DP_MODEL','breaks')
assert variant in ('edge','breaks','strata','fines','cut','detail')
out=work/variant
keys=route+types+['Above','Return']
sets={'West':route[:4],'Middle':route[4:7],'East':route[7:],'Gutter':types[:4],'Failures':types[4:],'Reverse':['Above','Return']}
def frame(k,new):
    return Image.open((out/'severe' if new else work/'after')/(k+'.png')).convert('RGB')
def sheet(name,names):
    w=768;h=min(512,1512//len(names)-38)
    pic=Image.new('RGB',(1566,62+(h+38)*len(names)),'#101819');dr=ImageDraw.Draw(pic)
    for i,label in enumerate(('Previous road','Fracture and debris' if variant in ('strata','fines','cut','detail') else 'Heavier edge damage')):
        dx=11+i*778
        dr.text((dx,7),label,font=font(27),fill=['#e6e8e7','#ffc989'][i])
        for j,k in enumerate(names):
            y=51+j*(h+38)
            f=labels[k];dr.text((dx+1,y+3),f[0],font=font(18),fill='#d1dcdb')
            dr.text((dx+w-2,y+3),str(round(f[2]+151))+' m',font=font(18),anchor='ra',fill='#91bcb9')
            cy=.88 if k in route else .54
            pic.paste(ImageOps.fit(frame(k,i),(w,h),method=Image.Resampling.LANCZOS,centering=(.5,cy)),(dx,y+31))
    pic.save(out/(name+'.jpg'),quality=93,subsampling=0)
def compare():
    import avenue_gallery as ag
    before=ag.report('after')
    ag.work=out
    now=ag.report('severe')
    ag.work=work
    mesh=json.loads((out/'mesh.json').read_text())
    assert all(now['views'][k]==v for k,v in before['views'].items()) and before['host']==now['host']
    assert before['scene']==mesh['original'] and now['scene']==mesh['new']
    for log in [work/'after/engine.log',out/'severe/engine.log']:
        text=log.read_text(errors='replace')
        assert 'Created DLSS' in text and 'RTX 4060' in text
        assert (str(out/'district') in text)==(log.parent.name=='severe')
    for f in ('before','after'):(out/f).mkdir(exist_ok=True)
    for k in keys:
        shutil.copyfile(work/'after'/(k+'.jpg'),out/'before'/(k+'.jpg'))
        shutil.copyfile(out/'severe'/(k+'.jpg'),out/'after'/(k+'.jpg'))
    summary={}
    for k in keys:
        d=np.abs(np.asarray(frame(k,False),dtype=float)-np.asarray(frame(k,True),dtype=float)).mean(axis=2)
        summary[k]=[round(float((d[448:]>12).mean()*100),2),round(float(d[448:].mean()),2)]
    print('lower-half percent differing by >12 and MAE',summary)
    (out/'results.json').write_text(json.dumps(dict(prior=before,revised=now,lower_half=summary),indent=2))
    for f,items in sets.items():sheet(f,items)
    sheet('Street',['Block','West','End'])
    sheet('Edges',['Joint','Sink','Lift'])
    page=Path(__file__).with_name('avenue.html').read_text(encoding='utf-8-sig')
    page=page.replace("group='Street tour',pair=false","group='Street tour',pair=true").replace("pair=group=='Before / after'","pair=true")
    page=page.replace("'Before / after':all.filter(k=>frames[k].pair)","'All views':all.slice().sort((a,b)=>frames[a].m-frames[b].m)")
    page=page.replace('ORIGINAL','PREVIOUS').replace('VARIED','HEAVIER').replace('Original pavement','Previous pavement').replace('Reveal original','Reveal previous')
    page=page.replace('Open full frame','Open heavier version').replace('<a id="open"','<a id="prior" target="_blank">Open previous version</a><a id="open"').replace("$('base').src=","$('prior').href=$('base').src=")
    page=page[:page.index('<footer>')]+'<footer>'+''.join('<a href="'+k+'.jpg">'+k+'</a>' for k in [*sets,'Relief'])+'<a href="Notes.md">Measurements</a>'+page[page.index('</footer>'):]
    rows={k:dict(name=labels[k][0],detail='Drag the slider to compare the same camera. Previous pavement on the left, heavier breaks on the right.',m=round(labels[k][2]+151),type=k in types,pair=True) for k in keys}
    (out/'Del-Playa.html').write_text(page.replace('@@FRAMES@@',json.dumps(rows)),encoding='utf8')
def package():
    files=[f for ext in ('*.jpg','before/*.jpg','after/*.jpg','*.json','*.html','*.md') for f in out.glob(ext)]
    with zipfile.ZipFile(out/'Edge-comparisons.zip','w') as z:
        for f in files:z.write(f,f.relative_to(out))
    with zipfile.ZipFile(out/'Edge-comparisons.zip') as z:
        assert z.testzip() is None
        print('validated',len(z.namelist()),'entries, bytes',(out/'Edge-comparisons.zip').stat().st_size)
if __name__=='__main__':package() if '--pack' in sys.argv else compare()


