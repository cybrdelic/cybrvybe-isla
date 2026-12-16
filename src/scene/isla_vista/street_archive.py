"""Portable local review. All HTML links are relative to the two archived folders."""
from street_gallery import test,out,views,Image,lab
from zipfile import ZipFile,ZIP_STORED
import json
def archive():
    files=[out/'cameras.json']
    for name,_ in views:
        files.extend((out/(name+'.png'),test/f'matched-{name}.png',test/f'new-{name}.png',test/f'{name}-pair.jpg'))
    files.extend(test/t for t in ['Compare.html','All.jpg','Mesh.jpg','Filters.jpg','matched-Low.png','matched-Lip.png','Joint-detail.jpg','Together-detail.jpg','Notes.md','Answer.md','matched.json','after.json','durations-ms.json','bands.json','joints-new.json'])
    files.append(test/'House-detail.jpg')
    for path in files:
        assert path.stat().st_size>0
        if path.suffix=='.png':
            with Image.open(path) as im:
                assert im.size==(1536,1024)
                im.verify()
    dst=test/'6570-comparisons.zip'
    with ZipFile(dst,'w',ZIP_STORED) as pack:
        for path in files:pack.write(path,path.relative_to(lab).as_posix())
    with ZipFile(dst) as pack:assert pack.testzip() is None
    print('Verified',len(files),'files',dst.stat().st_size,'bytes')
if __name__=='__main__':archive()
