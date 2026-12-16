"""Build a local, linked inspection sheet. No source photos are copied."""
from pathlib import Path
from html import escape
out=Path(__file__).resolve().parents[1]/'out'
district=out/'district'
def image(key,caption):
 if key.endswith('.png'):
  src=district/key
 else:
  src=max((out/'agents').glob(key+'-*/frame.png'),key=lambda p:p.stat().st_mtime)
 assert src.is_file()
 url='../'+src.relative_to(out).as_posix()
 return f'<figure><a href="{url}"><img loading="lazy" alt="{escape(caption)}" src="{url}"></a><figcaption>{escape(caption)}</figcaption></figure>'
html="""<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Del Playa · East</title>
<style>body{background:#faf7ef;color:#202d34;font:17px/1.5 system-ui;max-width:1220px;padding:4vw;margin:auto}
h1,h2{font:normal clamp(2rem,5vw,4.5rem) Georgia;margin:.35em 0}h2{font-size:2em;border-top:1px solid #aab4b4;margin-top:2em;padding-top:.6em}
p{max-width:75ch}section{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,420px),1fr));gap:18px}
figure{margin:0}img{width:100%;height:auto;display:block}figcaption{padding:.7em 0;font-size:.9em}a{color:#165967}</style>
<small>ISLA VISTA &nbsp; / &nbsp; DEC 2026</small><h1>Del Playa toward UCSB</h1>
<p>Follow the decreasing house numbers past El Embarcadero. These are selected views from the district pass. Click a picture for the full image. The street photos show architectural references from different viewpoints. Room layouts are inferred.</p>"""
for title,left,right in [
 ('6563 · Red balcony',('6563-00.png','Street photograph'),('DPglass','Eight flat panels with separate edge normals')),
 ('6518 · Gables',('6518-00.png','Street photograph'),('DP6518','Blue cladding and staggered rooflines')),
 ('6521 · Covered court',('6521-00.png','Street photograph'),('DPentry','Street entrance and carport')),
 ('6521 · Kitchen',('DProom','Before connecting the pendant to a light source'),('DPcook','Same camera after the lighting pass')),
 ('6521 · Seating',('DPsettle','Kitchen light blocked by partition'),('DPbench','Same camera with a separate ceiling fixture')),
 ('Upper floor',('DPbed','Bedroom facing the partition'),('rooms.png','Untextured room and stair details')),
 ('Street level',('DPside','Existing block'),('DPdrive','Eastward view toward the edge of the map')),
 ('Coast and lots',('DPbluff','Bluff and rear elevations during development'),('east.png','Untextured views of the extension')),
 ('Geometry checks',('guards.png','Balcony inspection'),('garage.png','Four parked vehicles from two angles'))]:
 html+=f'<h2>{title}</h2><section>{image(*left)}{image(*right)}</section>'
html+='<p>Private path-traced inspection frames from successive builds have visible sampling noise. These captures do not measure gameplay performance. <a href="../../docs/del-playa-east.md">Technical notes and checks</a></p>'
(district/'review.html').write_text(html,encoding='utf8')
print('out/district/review.html')
