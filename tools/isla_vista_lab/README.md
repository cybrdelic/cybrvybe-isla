# Del Playa material and lighting checks

## Live Studio workflow

Open the desktop shortcut for Del Playa or `renders/6570/growth/Open palm study.cmd` for the palm study. On Windows a second Isla Vista launch in this checkout asks the existing Isla Vista window to come forward. An explicit request for the other folder changes the source in the same window. An ordinary export never switches folders. Other scenes, batch jobs and explicit tours stay independent.

Auto-reload appears under the scene selector. The file watcher samples the active block.gltf, block.bin, cameras.txt, interior.txt and map files every 650 ms. A change must persist for a second observation. An in-progress .publishing marker prevents partial reloads and is removed only by a successful publish. Rerun a failed export before expecting new revisions. A loading overlay is normal while Studio validates the incoming pack, rebuilds acceleration structures and uploads textures. There is no source-code or Blender recompilation in the watcher. Rebuild assets normally. Play mode, placed assets, added fixtures and nondefault studies defer automatic replacement. Minimized windows process changes on restoration.

The replacement keeps the viewport, daylight, render settings and individual surface sliders matched by material name. The previous scene stays active if a replacement lacks a usable camera or valid block and buffer pair. Changes during import cause the candidate to be rejected. The watcher tracks timestamps and sizes. Editors preserving both must touch the affected files after writing. Texture-only changes bypass the stale cooked pack.

Use `build-fast/cybrvybe_studio.exe --isla-status` and `--isla-capture` to check or capture the existing viewport without creating another renderer. A successful capture request is asynchronous. Wait for a fresh renders/6570/live-session.png. Running growth_site.py skips its separate renderer when Studio is active. Supply --proof for a deliberate nine-camera comparison. The live_check.py regression uses an isolated event namespace and a disposable block copy.

The scene is registered under `isla-vista`. The engine reads the generated content under `assets/isla_vista`. The Windows desktop link launches Studio at camera 0. Reopen it after replacing an installed block. Generated assets and the Blender library are local.

## What the tests isolate

The original export bound roughness maps to 0 of 258 materials. The courtyard revision reached 118 of 269. The finished export covers all 269. Twenty materials use scanned roughness and the other 249 use inferred surface data. Thirty maps are shared by material family. Preserve coordinates wherever present. Where missing, choose among five metric planes using the tenth percentile of projected triangle areas after unit normalization. This limits stretching but can still stretch steep faces. Expect brighter and broader specular lobes to vary locally. A diffuse wall viewed head-on can remain almost unchanged. A black blue channel would erase metallic reflections. Leave that channel white for metal and preserve the factor.

The Cycles file packs the maps as non-color data with metric box projection. Existing shader variation gets an 18 percent contribution from the new map. Placement and lighting can differ from glTF. The new sky and pavement adjustments target the real-time module. Keep Registered Block.blend beside Isla Vista Finishes.blend.

The engine uses the linear green channel times roughnessFactor, including in the primary hit routines of rt_shared.glsl. In compare.py, replace each texture by its channel mean times the same factor while keeping geometry, cameras, light, and normals fixed. The 6 matched pairs at 1280 × 720 with 42 static frames per view produced mean absolute RGB differences of 0.60 to 1.01 on the 8-bit scale. Sampling and reconstruction also contribute. This test preceded the new daylight. Files are under renders/matching.

The earlier material export lost the distinction between cement paste, exposed aggregate and runoff. Expect improved separation across the walk, curb face, and drain when using distinct linear reflectances, actual surface slopes and distances to the modeled joint vertices. Deposits should taper away from the recesses. The new sand finish includes a correlated height gradient. No geometry is added by the material passes. The clear probe is a procedural approximation. It leaves direct sunlight to a single analytic source. Southwest sun and lower ambient fill aim to preserve the bright sidewalk without washing out the shadow beneath the balcony. Alternatives under renders/light-* cover the previous dome, west sun, procedural atmosphere and the new dome with and without the street treatment. The right column in renders/daylight.jpg includes a real 6570 photo with a different viewpoint. Foliage, distant cliffs and some neighboring façades still diverge visibly.

## Historical test configuration

Use the 6570 instructions below for current assets. The old run order and counts in this section describe the archived block.

Use PowerShell from this worktree with the existing local Blender source and pavement scans. The Python tools need Python 3.12, NumPy, Pillow, SciPy and OpenCV. The proof sheets use Segoe UI on Windows.

```powershell
$iv = 'src/scene/isla_vista'
$tour = '../isla-63/world/block/tour'
python "$iv/surfaces.py"
python "$iv/road.py" $tour
blender --background --factory-startup --python-exit-code 1 --python "$iv/export.py" -- $tour --stage
python "$iv/roughness.py"
python "$iv/audit_finishes.py"
blender --background --factory-startup --python-exit-code 1 --python "$iv/cycles_finishes.py"
python "$iv/dome.py"
python "$iv/relief.py"
& ./scripts/dev_build.ps1 -All -NoSyncRelease
& "./$iv/install.ps1"
python "$iv/capture.py" show
python "$iv/verify.py"
& "./$iv/studio.ps1"
python "$iv/capture.py" bench
python "$iv/compare.py"
python "$iv/proof.py"
```

Keep the archived roughness-only frames under renders/rough-only for the left column. Rerunning compare.py replaces the scalar study with a matched pair using the currently installed lighting. Run outside Python optimized mode so assertions stay enabled.

The audit compares the original binary prefix byte for byte and checks that all index, normal, position and material bindings are preserved. Missing UVs, a constant mesh UV set, a uniform texture, or blue-channel loss on metal fail installation. The image deviation threshold of 0.5 code values exceeds half a quantization step. The camera tolerance is 0.1 mm and 0.0001 in unit-vector norm to accommodate float conversion while remaining below a pixel at street distance.

## Measurements

NVIDIA RTX 4060 Laptop GPU, Vulkan, hardware RT, one sample per pixel, DLSS Ray Reconstruction at 858 × 482 internal and 1280 × 720 output. Each run uses eight warm-up frames and 36 orbit frames. Discard the first run for startup. These are GPU pass times in milliseconds. They exclude presentation.

| Scene | Three measured runs | Texture upload |
| --- | --- | --- |
| Scalar control | 9.594, 9.711, 9.429 | 168 MB |
| Roughness maps | 9.315, 9.117, 9.140 | 225 MB |
| Maps, street finish and daylight | 9.719, 10.115, 9.721 | 245 MB |

The runs were sequential. Small differences cannot establish a speedup. Studio also presented six 60-frame stops at 1440 × 810, including a round trip through Cornell. See renders/studio.log and renders/studio-*.png. The street clip has 150 frames at 30 fps.

## 6570 architectural and lawn revision

The 6570 site photograph constrains proportions and camera pose. It is never sampled as the building color. The macro cameras inspect three-dimensional joints and vegetation under different illumination. Concealed construction and blade populations are inferred. They are not survey measurements.

Run from the engine directory. For Blender steps use background mode with factory startup, Python exit code 1 and the specified module script. The original tour, its linked libraries, and the camera and lighting JSON files in renders/6570 are required.

1. Run survey6570.py to regenerate the site study when necessary. Run fabric6570.py on that study. It calls balcony6570.py and sward6570.py to produce 6570 Fabric.blend. Inspect renders/6570/fabric/audit.json before proceeding.
2. Run palm_views.py cameras and palm_skin.py --prepare with Python. Run palm6570.py in background Blender to load 6570 Fabric.blend and save 6570 Palms.blend. Run export.py in Blender with arguments `-- ../isla-63/world/block/tour --stage`. Run roughness.py, relief.py, finish_response.py --reuse, surface_optics.py, palm_skin.py and audit_finishes.py --relief with Python in that order. Run install.ps1 to verify both staged and installed channels. Rebuild the engine and Studio when changing module.cpp. Reopen the scene to refresh assets.
3. Run cycles_finishes.py in Blender and then cycles6570.py with `-- after`. These pack the roughness maps into 6570 Survey.blend, preserve native shader graphs and use the same sun direction and cameras. The BSDF implementations differ. 4 and 192 spp grass views both disable denoising. Both should have the same physical contours, while low-sample noise should be stronger.
4. The two controls in renders/6570/fabric are the original lawn (old) and a pre-foliage build with the new blade profiles (opaque). The latter precedes the final cutout at the roof. For the same final geometry, retain a CLI copy from before the module change as build-fast/cybrvybe_before_leaf.exe. Run macro6570.py with `neutral installed stage-west repeat`. The neutral run sets contrast and saturation to one on that previous binary. Installed uses the same values with leaf shading. Expect the strongest change on backlit leaves. Glass and walls should remain outside this override. A low-sun render is a separate lighting test. Studio startup and return are checked by sponza_check.ps1 using a separate instance.
5. Run capture6570.py with `after:rt live:ref192 live:albedo live:normals live:depth`, then evidence6570.py and details6570.py. Review the clay images as well as material passes. The photo mismatch score tracks camera and appearance together and cannot measure realism.

### Geometry and performance limits

The 13 assemblies use swept sections, notched decks, fitted joinery, and millimetre relief. Triangle BVHs reject overlaps inside each new mesh except triangles sharing a vertex. Each new mesh is also checked against the other new meshes and seven existing ones named in the report. This test does not certify all existing parts against one another, coplanar duplicates, blades, hidden rooms or the block. The grass model is a static, seeded growth approximation. Patches are instanced on the local soil tangent with varying heights. There is no wind, full plant scattering, or blade collision simulation.

On the RTX 4060 Laptop the macro test uses 1440 × 810, 1.0 scale and DLSS RR. Each camera settles over 48 real frames and saves the last. The first shot includes warm-up. Do not interpret these short moving averages or still captures as sustained gameplay frame rates. The 7.37 million grass triangles use 24 shared patch meshes. Instancing limits storage, while traversal and leaf filtering can still be expensive.

## 6570 palm study

Use the existing earlier and grade-before captures as fixed baselines. The second records the same grade before root growth. Keep the camera and sunlight fixed. After cycles_finishes.py run cycles6570.py with `-- palms` in Blender. This diagnostic isolates 6570 after saving the complete scene. The untextured override should retain scar shoulders, root contours and folded leaflets. It should lose the fine surface grain. Use Python to run palm_views.py with updated, repeat and sunset in separate invocations. Then run palm_check.py and show_palms.py proof. See renders/6570/palms for the sheets and validation.json.

The 2048-square sources use circumferential and axial coordinates. The loader limits texture dimensions to 2048. Each 16-bit signed-offset height sample represents (code − 32768) / 8192000 metres. The stem samples periodic, filtered height at the actual vertices. Residual gradients feed the normal map, with opposite V directions in Blender and glTF. The leaf relief is fine enough to stay in normals, above a modeled midrib. Per-tissue IOR values are estimates. Smooth, nonmetallic surfaces retain dielectric reflection at grazing angles. No artificial ambient occlusion is painted into the height map.

Each adventitious root advances in 8 mm steps at emergence, then 16 mm steps under directional persistence, gravity and local perturbations. A normalized kernel spreads displaced volume in proportion to burial depth. Check its integral before saturating local heave at 51 mm. A 3.3 sigma radius loses less than 1 percent of the integral. The grass patch at each affected location transfers the offset to the foot of each blade. The local buried segment ends at a depth or length limit. These are fixed, deterministic estimates of visible growth. No measured soil parameters, whole-plant physiology, wind response or root contact solver are available.

To repeat the build from 6570 Fabric.blend, run `./src/scene/isla_vista/build_palms.ps1` from the worktree. The optional -ReuseMaps switch requires all prepared textures and filtered fields from the same revision of palm_skin.py. Reference for the root initiation zone and diameter behavior is [UF/IFAS Palm Morphology and Anatomy](https://edis.ifas.ufl.edu/publication/EP473/pdf).

Use validation.json for repeated wall times in ms per frame, including readback and encoding. RTX 4060 Laptop, DLSS RR, native scale 1280 × 720, 28 frames per camera. Exclude the first warm-up shot, then compare the next six matching shots. Avoid inferring gameplay speed from this offline capture.

## Experimental growth model

The desktop scene retains the earlier planting. The isolated study lives in renders/6570/growth. Open palm study.cmd selects the local asset copy from its working directory. Studio loads the baked still-air geometry. The Blender study of the west specimen contains shape keys for solved load states at frames 1, 48 and 144. Intermediate frames interpolate, so they are unsuitable for measuring transient response.

From the engine worktree use the following commands after the palm texture build. The diagnostic mesher requires scikit-image and Numba. The plot uses Matplotlib.

```powershell
$iv = 'src/scene/isla_vista'
python "$iv/growth.py"
python "$iv/growth_test.py"
python "$iv/tissue.py" tree70 young mid wind weightless tree71 tree72 tree73
python "$iv/stem_load.py" tree70 young mid wind weightless tree71 tree72 tree73
python "$iv/mechanics_test.py"
python "$iv/mantle.py" tree70 young mid wind weightless tree71 tree72 tree73
python "$iv/mantle_test.py"
python "$iv/fronds.py" tree70 young mid wind weightless tree71 tree72 tree73
python "$iv/sleeve.py" tree70 mid wind weightless tree71 tree72 tree73
blender --background --factory-startup --python-exit-code 1 --python "$iv/growth_blender.py"
blender --background --factory-startup --python-exit-code 1 --python "$iv/growth_blender.py" -- --mantle
python "$iv/finish_grade.py"
python "$iv/growth_site.py"
python "$iv/growth_report.py"
```

Each palm starts after establishment. Weekly bud initiation uses spatial inhibition by younger primordia. Axial elongation responds to resource availability. Accumulated stress determines leaf release. Detachment sites change local strain and pigmentation in the epidermis. Tissue profiles, material properties and release thresholds are inferred. The solver uses separate plant domains, so neighboring palms do not compete with each other.

The root tips advance through a 67 × 67 × 16 water field with 32 mm cells. The available elongation work pays for moving soil and bending a composite root tip. If all directions cost too much the tip stalls. One generation of lateral roots branches from existing paths. A second water field holds root occupancy and weather fixed and omits the palm sink. A linear elastic foundation responds to the occupied volume with depth attenuation. The inspection surface samples the union of growing roots at 2.4 mm near the stem. The volume crops the ends. Trajectories can merge and fine laterals can fall below the grid resolution. Grain contacts, erosion, pullout and full soil hydraulics remain unresolved. Studio keeps subgrade detail only near the ground and adapts individual blades in unshared local grass meshes. The ground shading normals retain the original grade approximation.

Frond positions follow cumulative force and moment balance with fixed segment lengths. The no-load control should be straight. The constant-stiffness cantilever control approaches the small-deflection solution as the partition is refined. At 36 segments a relative error below 0.3 percent allows the quadrature and small-angle errors. The soil check compares the response to a continuous cosine mode at 19 samples per wavelength with absolute tolerance 0.003. These numerical tests establish neither species calibration nor physical accuracy at the address.

The west run has 53 insertions, 30 detachments and about 7 mm peak lift. See model.json, checks.json, mechanics-check.json and mechanics.png under renders/6570/growth. The normal growth_site.py build publishes the complete palms and frontage to the Isla Vista desktop shortcut. The original is saved under renders/6570/growth/before-frontage/assets/isla_vista. Preserve that input to keep rebuilds independent of the previous export. Use --study for a staging build or --proof for the fifteen fixed views. Experimental flags also stay in staging. Earlier site captures and speed measurements predate the stiffness model.

### What controls stiffness

Each retained leaf base supplies its own original surface triangles and two lateral margins. The model follows the [FAO description of fibrous sheaths](https://www.fao.org/4/T0681e/t0681e10.htm) and the [developmental study of folded leaflets](https://bsapubs.onlinelibrary.wiley.com/doi/10.3732/ajb.1100101). These are anatomical analogues. The ages, lateral coverage and strength distribution are inferred. A field of overlapping leaf sheaths decays in material coordinates. A bonded fraction remains under the free edges and vascular bundles continue beyond the disintegrating margins. Bare fraction in the JSON files counts angular and axial samples between the first and last retained nodes, excluding loose fibers and camera occlusion. It is neither a photographic pixel count nor an empirical species target.

The frond pass uses the existing deflected rib axes. Correlated spacing follows expansion of neighboring folds. Leaf opening and orientation depend on age and position. The section moment and weight drive bending. This approximates leaflet separation using a developmental schedule. It does not simulate cell death. In Studio double-click a surface in Orbit or unlocked Drone mode, then drag to orbit. Compact meshes pivot at their center and larger ones pivot on the hit. A swept camera sphere contacts static collidable triangles in both modes. Asset placement and Play retain their existing controls. The controller check uses a hidden window, direct ImGui input events and the existing 6570 model. The expected wall location comes from the authored garden profile. It should allow motion along the sidewalk and stop motion through either face.

[UF/IFAS on palm anatomy](https://ask.ifas.ufl.edu/publication/ep473) describes new leaves at the apical meristem, peripheral vascular bundles and adventitious roots. A palm lacks the vascular cambium that produces ordinary tree bark. The distinctive [leaf bases of a Canary Island date palm](https://trees.stanford.edu/ENCYC/PHOca.htm) are an example of spiral retention, not an identification of the photographed species. The model uses inhibition around recent primordia, variable internode length and retained bases at shed nodes above grade. No single fixed divergence angle or universal retention schedule is asserted.

The original retained geometry is archived in retained and checked against the actual export arrays. The separate wall reference is excluded from the palm fit. Each surviving base has an inner and outer surface and a torn rim. Per-column beam displacement comes from bending compliance and differential shrinkage. Normalize tangent steps before applying a one-sided contact envelope. The envelope is sampled and does not guarantee collision-free triangles. Fracture thresholds are assumed. The computational checks cover edge incidence, matched topology under changed loads, the closed-form beam limit and fiber attachment. No measurement of species, retention age or failure pressure was available. Use --smooth on growth_site.py to omit this last pass.

The baseline canopy uses a prescribed rigidity curve. Pass legacy=True to canopy for that comparison. The revised calculation integrates the stiffness of the soft core and denser rim over the same tapered, grooved section used by the mesher. Leaflet folds contribute to their second moment. The stem integrates a radial modulus gradient over its deformed cross sections. Crown loads transfer down to a fixed base in a one-way, small-slope solve. The grade stays fixed. Rebuild tissue before repeating stem_load because the bake guards against applying the displacement twice.

Old attachments press and pull on an elastic surface with vertical and circumferential tension. The seam is periodic and each end has zero axial flux. Constant pressure on uniform tissue should give pressure divided by foundation stiffness. Spatially varying pressure should smooth out, especially at shorter wavelengths. The numerical check allows 3e-5 relative error for the modal response given the 2e-5 residual threshold. The underlying texture supplies finer relief. Fiber bundles bond to that solved surface. Cross section, moisture, drying strain, gravity and wind govern their 3D rod solution. The 5 micrometer anchor tolerance is small compared with the 90 micrometer minimum thickness, while allowing single-precision vertex storage. Solver residuals and anchor errors measure internal consistency only.

Softer fronds should sag farther while retaining length. Doubling root radius at fixed curvature should multiply bending cost by sixteen. Turning off external loads should leave the prescribed dry curl intact. Rod midpoint quadrature errors should fall with the square of the segment count. The unloaded arc test allows 0.06 percent of length, just above the nine-step midpoint error. Failed equilibrium or invalid meshes should stop publication. Run the checks before export.

The Blender timeline contains solved states at frames 1, 48 and 144 with interpolation between them. Studio receives the still-air mesh. The model does not resolve cell division, individual vascular cells, crack propagation, every tissue contact or gust dynamics. The dimensions, hydration proxy, material moduli and failure thresholds are estimates. Background reading includes [palm bundle gradients](https://pmc.ncbi.nlm.nih.gov/articles/PMC2603245/), [palm petiole mechanics](https://bura.brunel.ac.uk/handle/2438/2320) and [root bending in poplar](https://pmc.ncbi.nlm.nih.gov/articles/PMC5066484/). These sources supply context rather than site calibration.

### Closed-book mechanics exercise

Trace a drying leaf base and a growing lateral root from stored state through the mesher into a Studio pixel. Suppose the radius doubles at fixed root curvature and a bundle doubles in thickness at fixed width and modulus. Predict the two rigidity ratios, which bending remains when gravity and wind are removed, and how to tell whether a bright scar comes from geometry. Explain what would make an apparently successful live reload display an old result. Check KEY.md afterward.

### 6570 garden wall and public walk

The current ThreeRT shortcut opens renders/6570/growth as its working directory. Treat both that folder's block and the root block as live. The growth pack is visible to Studio as soon as the publication marker clears. Avoid running experimental alternatives there. Keep the shortcut and its camera settings intact. Use a disposable checkout for comparisons with different solver flags.

For a complete mineral rebuild run mortar.py and then growth_site.py. For a targeted edge rebuild on the same topology run refloat.py --edges, sample_pour.py and front_install.py. The thin finishing film follows the [Sika application notes](https://usa.sika.com/en/construction/eifs-stucco/sikawall-products/stucco/finishes/sikawall-paint-gradestuccofinish.html) on suction and floating. The solver exchanges volume between adjacent surface cells according to their areas, differences in elevation, and the local wetness estimate. Only this exchange step conserves volume. Edge wear then removes material.

Spall.py computes the exposed edge profile in two directions, along the edge and across its bisector. An irregular fracture boundary sets the surviving depth. Moving vertices into the section preserves their order along each depth line. Shallow chips follow the tooled joints. The geometric loss limits in the final export are about 19.5 mm on the wall and 22.4 mm on the curb. These are appearance estimates. The method does not model the loading history or calculate a crack stress intensity. A gray material isolates geometric effects under the same camera and sun. The first pass made the size of pores proportional to the size of a chip, producing deep cavities. Bounding the pore variation reduced the error.

The fixed-camera inspections use Blender 4.5 Cycles on the CPU, five threads, six samples and two bounces at 752 by 456. Use finish_proof.py and finish_sheet.py for the two material versions. To inspect broken edges, write the word breaks to the file named selected in renders/6570/growth/frontage/mineral, run finish_proof.py and then break_sheet.py. The cutouts omit joint filler and adjacent surfaces.

The supplied street image guides the hardscape only. The sidewalk and curb follow the street grid. The garden wall follows the yard boundary at a different angle. The earlier local pour stacked on the public walk and used independent joint lines. The new export removes this duplicate surface and extends the whole district panel to the wall while preserving its curb line. It infers a continuous walkway where a previous driveway depression led straight into solid masonry. The source footprint is unchanged. Inspect the source and exported triangles with python src/scene/isla_vista/front_check.py. This probes ten transverse sections and counts elevations more than 2 mm apart. That threshold is larger than the modeled fine surface roughness. The test cannot establish clearance everywhere between probes.

The [Santa Barbara hardscape drawings](https://santabarbaraca.gov/sites/default/files/documents/Public%20Works/Engineering/Construction%20Standard%20Details%20-%20Section%20H-Hardscape.pdf) show the relationship of formed edges, transverse brushing, joints and flow lines. The local city details provide scale references. They do not establish the dimensions of the actual construction in Isla Vista. The [Technical Services Information Bureau texture guide](https://omega-products.com/wp-content/uploads/literature/Plaster-Textures-and-Acrylic-Finishes.pdf) describes sand floats and the grooves left by rolling grains. The reconstruction assumes cement plaster over a masonry core, aggregate loss near exposed edges and a stained band at grade. It does not model concrete curing or the chemistry of weathering.

The earlier 1.28 m repeat remains available via finish_grade.py and pour.py --baseline. The main process starts with mortar.py. It samples air voids, sand and exposed aggregate from assumed size distributions, presses down high points and generates 2048 pixel color, normal, roughness and height maps. A sample spans about 0.40 mm on plaster, 0.51 mm on pavement and 0.46 mm on the curb before UV distortion. The saved height encoding uses 14,000 steps per mm about 32,768. Studio receives displaced triangles, linear normal and roughness channels and sRGB color.

Tooling.py works in metres on each entire surface. Pressure from a later plaster stroke partially erases earlier marks. The model moves displaced material toward the shoulder of an arc and exposes cooler base plaster in broken patches. Concrete bristle contact decreases at the tooled perimeter. Wear on the curb increases near the exposed nose. A smooth change of local grain coordinates keeps the microscopic pattern out of phase with neighboring strokes. Exact repetition of the fixed-size source maps remains possible. Long strokes, color drift, moisture and chips have no tile boundary. The model uses inferred parameters for appearance. It does not solve the chemical reactions in [NIST CEMHYD3D](https://www.nist.gov/services-resources/software/cemhyd3d) or resolve every particle described by the [FHWA texture guidance](https://www.fhwa.dot.gov/pavement/t504036.cfm).

Use pour.py to stage a frontage-only rebuild on the archived 6570 palm revision. It guards the untouched prefix and edits only the final geometry block. For a complete regeneration use growth_site.py after mortar.py. The desktop installation keeps the original camera list. Check intermediate results with finish_metrics.py, front_check.py and sample_pour.py before installing a staged export with front_install.py. Use audit_finishes.py --installed --relief afterward. For paired diagnostics run finish_proof.py in background Blender 4.5 then finish_sheet.py. These are CPU Cycles cutouts of the exported surfaces under a fixed oblique sun. Studio uses its own interactive lighting and camera.

Geometry should face the street even on recessed areas. The cross product of exported triangle edges is compared with the independent street direction. The signed projected area fraction should be above 0.83 to allow tilted, textured faces. The seam test samples 38,000 coordinates per material at the old and new map widths and twice those offsets. An exact repeat gives a correlation of one. The 0.09 tolerance allows spatially related grains while rejecting a strong periodic signal. This measures height sampling before rasterization or path tracing. It cannot establish that all views are free of repetition. Closer to the west palm, shorter edges carry more relief. Finer grains elsewhere rely on filtered surface shading.

Closed-book exercise. Follow a trapped sand grain from deposition and the later float stroke to the ray hit and shaded pixel. Explain how to tell an inverted wall from a reversed normal map, then predict which changes persist in a gray render. Check KEY.md after tracing the process.

Without notes, trace a single brush groove and the rounded top of the wall through surface generation, UVs, vertex displacement, shading and a displayed pixel. Explain why two sidewalk planes might look correct from overhead. Predict the result of double-clicking a panel and moving the camera sideways, then directly at the wall. Check KEY.md afterward.

Sources for the anatomy and coupling approach include [UF/IFAS](https://ask.ifas.ufl.edu/publication/ep473) and [CRootBox](https://pmc.ncbi.nlm.nih.gov/articles/PMC5906965/). The implementation here is a separate simplified numerical model.

## Closed-book exercise

Follow a texture-only publish from the temporary export marker through import, cache invalidation and a displayed frame. If the texture count and camera stay the same, what still has to change? How does a second launch differ from a request for a viewport capture?

Trace a dry interval from the soil grid through growing tips, grass competition, leaf shedding and a Studio pixel. Which variables must be held fixed to isolate palm water uptake? Predict the two mechanical controls and identify which changes require a fresh export.

Follow one root tip and one damaged scar from growth through the displayed pixel. Predict what survives a gray material override, a zero metal factor, a flipped V axis, and a change in sunlight. How could the volume test pass while grass still clips into the stem?

A grass blade looks nearly black on its sun-facing reverse side even at 192 samples. Trace the path from its authored surface through import, hit shading and presentation. Predict which of the four grass comparisons can isolate transmission and which can isolate noise. What would invalidate each test?

Trace one metal balcony fitting and a concrete slab from the source material to a displayed pixel. Predict the consequences of a black blue channel on each, a zero-area UV island, and a change in sun direction. Design a matched experiment to separate lighting, roughness and geometry. Check your reasoning afterward in KEY.md.
