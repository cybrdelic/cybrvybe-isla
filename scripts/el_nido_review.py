"""Link private photo studies to actual way IDs and local comparison views."""
import json
from pathlib import Path
from html import escape
from collections import Counter
from urllib.parse import urlparse
root=Path(__file__).resolve().parents[1]
out=root/'out/blocks'
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
src=read(out/'credits.json')|read(out/'dp-credits.json')
# Search result for 6522 El Nido redirected to the other street. Exclude it.
src.pop('6522 El Nido',None)
survey=read(root/'assets/isla_vista/del_playa_east.json')
fit=read(out/'fit.json')
def row(title,other):return '<div>'+title+'</div><div>'+other+'</div>'
def img(file,caption):
 assert (out/file).is_file(),file
 return f'<figure><a href="{file}"><img loading="lazy" src="{file}" alt="{escape(caption)}"></a><figcaption>{escape(caption)}</figcaption></figure>'
def grab(name):
 return '../agents/'+max((root/'out/agents').glob(name+'-*/frame.png'),key=lambda x:x.stat().st_mtime).parent.name+'/frame.png'
html="""<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width, initial-scale=1">
<title>El Nido and Sabado Tarde · field comparison</title><style>
body{margin:auto;max-width:1250px;padding:4vw;color:#213436;background:#f8f6ef;font:16px/1.5 system-ui}
h1,h2{font:normal 2em Georgia;border-top:1px solid #98aca9;padding-top:1em}h1{font-size:clamp(32px,5vw,72px);line-height:1;margin:.3em 0;padding-top:.35em}
h3{font-size:1.2em}p{max-width:80ch}figure{margin:0}img{width:100%;display:block}a{color:#186958}
figcaption{margin:.45em 0 1em}section{display:grid;gap:1em;grid-template-columns:repeat(auto-fit,minmax(min(100%,460px),1fr))}
article{border-top:1px solid #b3bfb6;padding:.55em 0;display:grid;gap:.4em;grid-template-columns:1fr 1fr}small{color:#58645e}</style>
<small>ISLA VISTA &nbsp; / &nbsp; FIELD COMPARISON &nbsp; / &nbsp; 15 DEC 2026</small><h1>El Nido and Sabado Tarde</h1>
<p>Head inland from Del Playa on El Embarcadero and turn east at El Nido. At the end of the lane the road curves north and joins Sabado Tarde. Turn west to return to El Embarcadero. The road at the campus boundary does not connect directly to Del Playa.</p>
<h2>The two sides of El Nido</h2><section>"""
html+=img('map.jpg','Survey aerial with building way suffixes')+img(grab('ENloop'),'Private Studio view from above Del Playa')+'</section><section>'
html+=img(grab('ENstreet'),'Looking west down El Nido')+img(grab('ENturn'),'Northbound bend at the campus edge')+'</section>'
html+='<h2>Original paving and palms</h2><section>'+img(grab('ENpave'),'Broom finish, rolled gutter and asphalt at El Nido')+img(grab('ENpalm'),'Shared palm meshes from 6570')+'</section>'
html+='<h2>Camera studies</h2><p>Each pair uses a listing photo and a CPU Cycles view of the exported mesh. The clay views exclude glass, moving doors, live vegetation and the original block. Fits use the first six landmarks. The two remaining points test features outside the fit. Distances are pixels at 1,100 px photo width. Listing capture dates are unknown.</p>'
notes=['Stone returns and stair placement. The neighboring building obscures more of the stair than in the photo.','Check the plaque and adjacent wing before treating the listing address as definitive. The tree is missing from the clay view.','The offset entry and siding are visible. The balcony and top window still differ in proportions.','Both stairs are visible. The court width and window spacing differ from the reference.']
for r,note in zip(fit,notes):
 label=r['photo'].split('-')[0]
 a=r['level'];b=r['tilt']
 html+=f'<h3>{label}</h3><section>'+img(r['photo'],'Local reference for comparison only')+img(label+'-1-clay.jpg','Tilt and roll enabled')+'</section>'
 html+=f'<p>{note} Level fit RMS {a["rms"]:.1f} px. Tilted fit RMS {b["rms"]:.1f} px. Held-out errors {b["holdout"][0]:.1f} and {b["holdout"][1]:.1f} px.</p>'
html+='<h2>Studio captures</h2><section>'
for name,label in [('ENstone','6516 El Nido'),('STcourt','6511 Sabado Tarde'),('ENgate','6501 El Nido'),('ENinside','El Nido interior study')]:html+=img(grab(name),label)
html+='</section><p>These private inspection frames use the reference path tracer and have visible noise. The game uses a separate real-time pipeline.</p><h2>Coverage by address</h2><p>Only four views have measured camera fits. A photo of an interior provides no evidence about the facade. Layouts and invisible faces are estimates. The listing photos are local study references and are excluded from the game. No redistribution rights assumed.</p>'
ledger=[]
for w in sorted(survey['wings'],key=lambda w:(w['street'],w['address'])):
 key=w['address']+' '+dict(DP='Del Playa',ST='Sabado Tarde',EE='El Embarcadero',EN='El Nido')[w['key']]
 photos=src.get(key,{})
 base=key.replace(' ','')
 refs=[dict(page=p,image=u,local=base+'-'+str(i)+'.jpg') for i,(u,p) in enumerate(photos.items(),1) if (out/(base+'-'+str(i)+'.jpg')).exists()]
 status='Survey only'
 if key in ('6518 Del Playa','6521 Del Playa'):status='Existing local photo study'
 if refs:status='Listing reference'
 if key in ['6518 El Nido','6546 El Nido','6515 Sabado Tarde','6533 Del Playa']:status='Interior or plan only'
 if key=='6517 El Nido':status='Deck, interior and plan'
 if key=='6541 Sabado Tarde':status='Rear studio only'
 if key=='6511 Del Playa':status='Ocean view, interior and plan'
 if any(r['photo']==base+'-1.jpg' for r in fit):status='Camera study'
 label=escape(status)
 if refs:label+=f' · <a href="{escape(refs[0]["page"],quote=True)}">{urlparse(refs[0]["page"]).hostname}</a>'
 ledger.append(dict(street=key,way=w['way'],coverage=status,source=refs,date=None,unseen='inferred',rooms='inferred'))
 html+='<article>'+row('<b>'+key+'</b><br><small>Way '+str(w['way'])+'</small>',label)+'</article>'
html+='<p>Mapped data © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>, ODbL. <a href="fit.json">Camera marks</a> · <a href="coverage.json">Evidence ledger</a> · <a href="../../docs/el-nido.md">Reproduction notes</a></p>'
(out/'coverage.json').write_text(json.dumps(ledger,indent=1))
(out/'review.html').write_text(html,encoding='utf-8')
print(Counter(r['coverage'] for r in ledger))
