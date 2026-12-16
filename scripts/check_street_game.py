from check_studio_ui import run, root
from PIL import Image

if __name__=='__main__':
    candidates=list((root/'out/agents').glob('movement-*/frame.png'))
    if candidates:
        bg=max(candidates,key=lambda p:p.stat().st_mtime)
        (root/'out/street-background.rgb').write_bytes(Image.open(bg).convert('RGB').resize((768,576)).tobytes())
    run('check_street_game.cpp')
    for n in range(7):
        src=root/f'out/street-{n}.ppm'
        Image.open(src).save(src.with_suffix('.png'))
