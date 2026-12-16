"""Check all local review images, dimensions, scene identity and outgoing links."""
from road_cameras import folder,angles
from road_gallery import gallery
from PIL import Image
from zipfile import ZipFile, ZIP_STORED
import re,json
def make():
    gallery()
    files=set(re.findall('(?:src|href)="([^"]+)"',(folder/'Compare.html').read_text(encoding='utf8')))
    files.update(['Notes.md','Answer.md','Compare.html','mix.json','fracture.json','audit.json','repairs.json','before.json','survey.json','after.json','timings-ms.json'])
    assert json.loads((folder/'after.json').read_text())['scene']==json.loads((folder/'install.json').read_text())['scene']
    for name in list(angles)+['Repeat']:
        src=folder/f'after-{name}.png'
        assert src.stat().st_mtime_ns>(folder/'after.json').stat().st_mtime_ns
        with Image.open(src) as im:
            assert im.size==(1536,1024)
            im.verify()
    archive=folder/'6570-road.zip'
    with ZipFile(archive,'w',ZIP_STORED) as out:
        for name in sorted(files):
            assert (folder/name).is_file()
            out.write(folder/name,name)
    with ZipFile(archive) as out:assert out.testzip() is None
    print('Checked',len(files),'linked files',archive.stat().st_size,'bytes')
if __name__=='__main__':make()
