"""Retrieve public road condition photographs for inspection only."""
from pathlib import Path
import requests,bs4,io,concurrent.futures,json,urllib.parse
from PIL import Image,ImageOps
root=Path(__file__).resolve().parents[4]/'renders/6570/growth/pavement-lab/refs'
root.mkdir(exist_ok=True)
urls={'nps':'https://www.nps.gov/subjects/transportation/images/Asphalt-Fatigue-and-alligator-cracking.jpg','municipal':'https://311.town.billerica.ma.us/media/billerica/report/photos/69e257cdfe58583d9e007414/report.jpg','tensar':'https://www.tensar.pl/getmedia/a57d9235-770f-46d7-8916-648f5df46b2d/Saughtree%20Station%20-%20Severe%20Alligator%20Craacking.png'}
sources={}
for tag,url in [('fhwa','https://www.fhwa.dot.gov/publications/research/infrastructure/pavements/ltpp/13092/001.cfm'),('fatigue','https://pavementinteractive.org/reference-desk/pavement-management/pavement-distresses/fatigue-cracking/'),('pothole','https://pavementinteractive.org/reference-desk/pavement-management/pavement-distresses/potholes/')]:
    try:
        r=requests.get(url,timeout=9)
        print(tag,r.status_code,flush=True)
        for k,im in enumerate(bs4.BeautifulSoup(r.content,'html.parser').find_all('img')):
            t=im.get('alt','')+' '+im.get('src','')
            if any(w in t.lower() for w in ['fatigue','pothole','raveling','alligator']) and im.get('src'):
                key=f'{tag}-{k}'
                src=urllib.parse.urljoin(url,im['src'])
                if src.startswith('https://') and urllib.parse.urlparse(src).netloc==urllib.parse.urlparse(url).netloc:
                    urls[key]=src;sources[key]=[url,t]
    except Exception as e:print(type(e).__name__)
def photo(item):
    key,url=item
    try:
        r=requests.get(url,timeout=12);r.raise_for_status()
        im=ImageOps.exif_transpose(Image.open(io.BytesIO(r.content))).convert('RGB')
        im.thumbnail((1280,1150))
        if im.width>=180:
            im.save(root/(key+'.jpg'),quality=95)
            print(key,im.size,flush=True)
    except Exception as e:print(key,type(e).__name__,flush=True)
with concurrent.futures.ThreadPoolExecutor(4) as pool:list(pool.map(photo,urls.items()))
(root/'references.json').write_text(json.dumps(dict(urls=urls,sources=sources),indent=2))
