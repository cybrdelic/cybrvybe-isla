"""Compare both display branches against the identical reconstructed image.

This instruments only a temporary private shader. Green means both paths ran.
Red means a difference exceeding one display code. Blue marks any difference
after the original RGBA16F storage rounding. The HUD stays out of the readback.
"""
from argparse import Namespace
from unittest.mock import patch
from PIL import Image
import studio_agent

original = studio_agent.snapshot


def snapshot(folder, working):
    exe = original(folder, working)
    shader = folder/'shaders/tonemap.comp'
    src = shader.read_text()

    def edit(a,b):
        nonlocal src
        assert src.count(a)==1, a
        src=src.replace(a,b)

    edit('void storeDisplay(', 'vec3 encoded;\nvoid storeDisplay(')
    edit('imageStore(uOutputLDR, px, vec4(outColor, 1.0));','encoded = outColor;')
    edit('void main() {', '''void main() {
    vec3 direct = vec3(-1.);
    bool checked = false;
    bool airOK = false;''')
    # 768 and 576 are both multiples of eight. All lanes must reach the
    # reference tile barrier even when the optimized display branch runs.
    edit('if (any(greaterThanEqual(px, outSize))) return;', '')
    edit('''storeDisplay(px, max(vec3(0.0), color), casPeak);
        return;''', '''storeDisplay(px, max(vec3(0.0), color), casPeak);
        direct = encoded;
        checked = true;''')
    edit('    // Cooperative 10x10', '''    if (uSettings.envMapParams.z < -1.5) {
        vec4 legacy = sampleAirColumn();
        airOK = all(equal(legacy, vec4(airFill,cameraBeam)));
        cameraBeam = legacy.w;
        airFill = legacy.rgb;
    }
    // Cooperative 10x10''')
    edit('storeDisplay(px, sharpened, casPeak);','''storeDisplay(px, sharpened, casPeak);
    bool differs = packHalf2x16(encoded.xy) != packHalf2x16(direct.xy)
                || packHalf2x16(encoded.zz) != packHalf2x16(direct.zz);
    bool fail = any(greaterThan(abs(encoded-direct),vec3(1./255.)))
             || any(isnan(direct)) || any(isnan(encoded)) || any(isinf(direct)) || any(isinf(encoded));
    imageStore(uOutputLDR, px, vec4(fail ? 1. : 0., checked && airOK ? 1. : 0., differs ? 1. : 0., 1.));''')
    shader.write_text(src)
    return exe


if __name__=='__main__':
    args=Namespace(name='sameInput',avatar=True,walk=True,preset=32,frames=12,
                   working_shaders=False,render_check='optimized')
    # No diagnostic binary or pipeline is published to the shared cache.
    with patch.object(studio_agent,'snapshot',snapshot), patch.object(studio_agent,'private_pipeline_cache',return_value=False):
        folder=studio_agent.run(args)
    im=Image.open(folder/'frame.png').convert('RGB')
    assert im.size==(768,576)
    counts=[sum(band.histogram()[128:]) for band in im.split()]
    print('over tolerance, both branches and exact air, different half:',counts)
    assert counts[0]==0 and counts[1]==im.width*im.height
