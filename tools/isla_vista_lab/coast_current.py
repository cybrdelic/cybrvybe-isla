"""Render the published view in a private game session."""
from private_capture import capture_view
from publish_studio import ROOT,BUILD,STUDIO,digest
import json,subprocess as sp,time,re
from PIL import Image
lab=ROOT/'renders/6570'
dest=lab/'weather/coast'
def log():return live.read_text(errors='replace')
capture,live=capture_view("coast_current")
with Image.open(capture) as im:
    im.thumbnail((1440,1080))
    im.convert('RGB').save(dest/'studio.jpg',quality=94)
receipt=json.loads((BUILD/'published-studio.json').read_text())
checks={str(p.relative_to(ROOT)):receipt['inputs'].get(str(p.relative_to(ROOT)))==digest(p) for p in
        [ROOT/'src/scene/isla_vista/breeze.hpp',ROOT/'src/renderer/renderer_frame.cpp',*[ROOT/'shaders'/s for s in ('sky.glsl','restir_di.comp','pathtrace_gi_body.glsl','tonemap.comp')]]}
checks['exe']=digest(STUDIO)==receipt['installed'][STUDIO.name]
checks['runtime']=all(digest(BUILD/p)==digest(ROOT/p) for p in checks if p.startswith('shaders'))
checks['camera']=re.findall(r'Captured current view at (.+)',log())[-1]
checks['time_ns']=capture.stat().st_mtime_ns
print(checks)
(dest/'active.json').write_text(json.dumps(checks,indent=2))
(dest/'presented.log').write_text(log())
