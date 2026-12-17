# Answer key

## Frontage and navigation

Brush channels run transverse to walking. Bristle spacing varies along the direction of travel. The material gradient perturbs shading, while the rounded return changes the silhouette and hit tests. Roughness controls highlight spread. In an overhead view the closest layer can hide the duplicate below it. Oblique inspection, depth samples at fixed coordinates, and a gray override isolate those effects. Double-click builds a lens-adjusted ray from the click location. The camera uses a compact object center or a local surface hit as pivot. A swept sphere accounts for the near plane. Tangential motion continues, and the component moving through the wall is removed. A preset jump and a Play camera take different paths.

## Palm mechanics

The weekly water and growth history controls extension, shedding and hydration. A shed base loads the periodic elastic surface. Local damage selects strand attachment sites. Moisture, age and cross section enter the strand rigidity. At fixed width and modulus doubling thickness multiplies rigidity by eight. Removing gravity and wind leaves drying curvature, tissue pressure and the unloaded leaf insertion angle.

A lateral starts on an existing trajectory. At fixed material, shape proportions, curvature and step length, doubling the radius multiplies bending work by sixteen and soil work by four. Candidate work limits elongation. Occupancy changes water demand, soil displacement and grass response. Sample the union of trajectories for the inspection surface. Very thin roots can disappear in that sampling step.

Compare matching gray and textured oblique views. A silhouette or cast shadow that survives removal of color and normal maps points to geometry. Check the mesh too, since interpolated normals influence brightness. Bake the new meshes, run the checks and export the study. Verify the active asset root, publishing marker, reload log, frame timestamp and camera. An unchanged source bake or a successful reload of the main variant leaves the old palm onscreen.

### Live reload

The renderer sees the published source only after the marker clears and metadata stabilizes. A texture edit invalidates the cooked pack even when the glTF and binary stay unchanged. The importer prepares an independent scene, checks that the source is unchanged, rebases explicit sliders and advances all scene versions before GPU synchronization. Equal mesh counts cannot guarantee equal data. The fixed Windows event for a second launch requests focus or a variant switch. A capture event instead saves the active viewport without applying any supplied pose.

### Growth model

Rain enters the upper cells and diffusion redistributes water. Root demand and grass uptake decrease it. Resource availability affects meristem timing, elongation and damage. A detached leaf leaves an attachment site whose stress field moves vertices. Root occupancy generates vertical displacement and competing water demand reduces grass biomass. Keep occupancy, forcing, shade and grass rules identical between the two water fields. Switch off only the palm sink in the counterfactual. Removing gravity and wind leaves the rod straight. A transverse steady wind bends the loaded rod downwind. The computed epidermis, roots and leaflet surfaces feed the site mesh, then the shader uses pigment, roughness, normals and IOR. Changes to growth or loading require regenerated geometry and a fresh site export for Studio. Moving the camera and changing sunlight do not.

### Palm growth and shading

The tip advances from the sampled stem. Its near-surface volume drives local soil lift, then the resampled grade and individual grass feet move. The scar profile and filtered height both affect vertices, silhouette and shadow. Fine height gradients affect shading through tangent normals. A gray override preserves the geometry and removes the mapped detail. Zero metalness preserves dielectric reflection through IOR. A V flip without correcting the normal green channel reverses the vertical slope response. Changing the sun moves real shadows. The volume check tests an integrated field before compaction, whereas grass clearance depends on sampling the patch transform and the local stem radius. Inspect the low camera and the opposite side separately.

### Grass and lighting

The plant generator folds the margins about a curved rib. The exporter writes normals, color and metric texture coordinates. The engine receives a double-sided opaque surface by default. Authored import skips the loader's vegetation guesses. The scene module assigns the thin-leaf coefficient after import, including on cache hits. The direct-light and secondary paths use this coefficient for backlighting and diffuse transmission. The ordinary glass transmission field is separate. Reconstruction and grading operate on the resulting signal.

Compare neutral against installed with fixed camera, light, geometry and renderer settings to test leaf response. Comparing old to installed changes many variables. Compare 4 and 192 undenoised Cycles samples of the same geometry to test noise. A light change, camera shift, different material or denoising in just one of those images would break the isolation. An edge-on zero-thickness surface can still vanish. More sampling cannot add a missing surface.

### Balcony and slab

1. The exporter evaluates Blender meshes and preserves material assignments and transforms. The finish pass retains UVs or appends a projected coordinate set. The street pass adds material layers and vertex colors to existing surfaces.
2. The loader reads linear metallic-roughness data. Green scales roughness and blue scales metalness. A black blue channel makes a metal behave like a dielectric. A concrete slab with zero metallic factor stays dielectric. Collapsed UVs can return the same value across the face despite a varied texture. Check individual triangles if the whole-mesh test passes.
3. A tilted sun moves shadows and changes which facets receive direct light. Roughness changes the width of reflections. It does not change the silhouette or move the edge of a cast shadow.
4. Lock viewpoint, exposure and light. Compare the texture to its mean and repeat with the same texture to estimate sampling noise. Then vary light alone. Inspect the clay view from another angle to identify missing relief. Verify the installed pack and an actual Studio frame after scene switching.
### Surface finishing

A projected grain protrudes above the local binder. A float presses high points and a trapped grain scores a channel with a shoulder. Another pass partially levels that shape. The wall profile carries signed displacement along its outward normal. Its triangles affect the silhouette and shadow visibility, and their interpolated vertex colors carry weathering. The local grain maps contribute albedo, roughness and tangent-space normal variation at the ray hit. A wrong geometric normal reverses signed movement even with textures removed. Reversing only the normal texture changes shading while leaving visibility and the silhouette intact. The gray override retains displaced ridges and chips and removes material color, roughness variation and mapped fine detail.

