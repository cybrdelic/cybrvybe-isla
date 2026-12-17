# Light transport at 6570 Del Playa

## What stays fixed

Camera, solar direction and intensity, material maps and receiver geometry must match within every pair. Dry weather must leave the wet material branch inactive. The camera can change recorded brightness but cannot feed that gain back into scene radiance. Along any single ray, more suspended material cannot increase direct transmittance. A shading path with blocked direct light contributes zero direct sunlight. Test shaded and sunlit areas independently.

Before testing, expect reduced cloud shading cost in broad clear regions, more accurate color bounce near the moving cloud edge, measurable but small changes to nearby air and a stronger effect on longer paths. The extra first-bounce work could offset cloud savings on a street view. Preserve dry sunny daylight for default Studio use. Zero cover, very low sun, saturated wetness and rapid shifts from sky to shade are boundary cases. Low sun can exceed the sampling budget, and a warm shader cache does not guarantee the engine can hold two pipeline sets simultaneously.

## Implementation and research

* [Guerrilla's clouds](https://www.guerrilla-games.com/read/the-real-time-volumetric-cloudscapes-of-horizon-zero-dawn) motivated separating weather, shape and erosion scales. The shader keeps the existing advected world-space deck and evolves its fine noise with height-dependent shear and a bounded vertical displacement. Its evolution is procedural. It does not solve fluid dynamics. At zero elapsed time the density matches the previous field. After the first two noise terms the largest possible remaining signed changes are 0.096 and 0.0435. Use those bounds to stop safely outside the smooth transition. The camera targets 4.6 m intervals and caps at 128 segments. For self-shadowing, keep one detailed near sample and filter four more distant ones instead of seven full evaluations. The initial candidate also filtered the overhead cap, which softened the interior too much. The final pass uses full density for this local probe. The second phase lobe broadens as the square of its anisotropy, with fitted scattering weights. This is a cost-controlled approximation to [volume transport](https://www.pbr-book.org/3ed-2018/Light_Transport_II_Volume_Rendering/Sampling_Volume_Scattering).
* [PBRT's path integrator](https://pbr-book.org/4ed/Light_Transport_I_Surface_Reflection/A_Better_Path_Tracer) gives the direct and indirect sampling framework. Use the shadow ray drawn on the finite sun also for the cloud column on an unoccluded first diffuse bounce. Keep a cheaper nine-step estimate for deeper bounces. The guided two-proposal estimator uses the true cosine hemisphere instead of mapping the bottom 1% of random draws onto an artificial ring. Both proposal weights remain in the PDF. Reflections use the outgoing ray's world origin, preventing the camera from dragging reflected clouds. The rough sky lookup is still filtered.
* [Hillaire's atmospheric model](https://sebh.github.io/publications/egsr2020.pdf) separates the sky from aerial perspective. The existing spectral table supplies diffuse mean sky radiance, including the lower hemisphere. An 8 × 8 workgroup integrates 64 spherical directions and a 64-point camera solar column cooperatively. Surface segments integrate the existing wind-driven humidity model at 2–12 midpoints, using Euclidean distance. Downrange cloud illumination blends toward a second column at 55% of the segment. Ambient fill uses the clear-sky table and an isotropic approximation. [Sea salt optics](https://agupubs.onlinelibrary.wiley.com/doi/full/10.1029/2004GL020628) motivate humidity dependence. The weather bands and concentrations are synthetic.
* [PBRT lens transport](https://www.pbr-book.org/3ed-2018/Camera_Models/Realistic_Cameras) motivates the cosine-fourth field response. Leave 25% of the ideal falloff after compensation, unless the separate vignette is enabled. The SDR shoulder has unit slope at its knee, scaling RGB together to avoid shifting hue. Manual exposure remains manual. Auto mode uses a bounded center-weighted meter with first-order EV response, faster into bright light than into shadow. [Filament's camera model](https://google.github.io/filament/Filament.md) describes EV and saturation exposure. Our tuning is a design choice, not a measured camera calibration.
* [Jensen et al. on wet materials](https://graphics.stanford.edu/~henrik/papers/egwr99/egwr99.pdf) distinguish diffuse darkening from a reflecting liquid interface. Sum internal diffuse returns for each albedo channel using A(1-R)/(1-RA) on both primary and indirect paths. Saturation and porosity interpolate from the dry surface. The existing standing film, normal and reflection model handles specular reflection. Test residual wetness without rainfall. Moisture is an input, not a forecast.

## Numerical checks

Run `python src/scene/isla_vista/coastal_checks.py` and `python src/scene/isla_vista/coastal_motion.py`. Output lives under renders/6570/weather/light. A 256-interval trapezoid integral with unpruned noise at 300 times over 20 minutes checks the shader-equivalent midpoint sample count. Keep mean error under one point of direct transmission and p95 under four, allowing localized edge errors. Doubling the reference resolution changed mean transmission by under 0.002 points. Mean errors at 34% and 53% cover were 0.342 and 0.333 points. The wind-following diagram isolates shape change from advection.

A unit Lambertian and a lower-half-only integrand return 0.99952 and 0.49970, within a 0.003 Monte Carlo budget. At 400 m the maximum absolute green transmittance error against 1,024 midpoint samples drops from 0.00819 to 0.00113 over 180 humidity states. A 65,536-angle Fresnel integral with index 1.333 gives R = 0.47459. Against its 72-term series the 0.473 approximation differs by less than 0.00076 of linear reflectance. A one-second adaptation step at 15–120 fps matches the exponential solution within 0.00001 EV. These check the estimators independently of the GPU images. The photo reference is isla-63/street/photos/6570-00.jpg. It is useful for material, sky and shadow relationships, not weather calibration.

## Reproduction

Run the following in cybrvybe-isla. Use a fresh label. The headless process reads the current growth pack, hashes referenced maps and uses the former shader snapshot in renders/6570/weather/cloud/studio-20261213-124511/after/shaders. The before and after directories preserve shader sources. Captures and full settings stay under renders/6570/weather/light. If reloading fails after the baseline is complete, append `--resume` to the study command to start a clean process against the same assets and executable. The report contains only matched pairs.

```
python src/scene/isla_vista/publish_studio.py --check-shaders
python src/scene/isla_vista/coastal_study.py newrun
python src/scene/isla_vista/coastal_report.py newrun
```

## Results for light2

The earlier light1 reload hit an LLVM memory failure. Its second half ran in a separate process under very different load. Exclude those measurements. The final light2 sequence successfully reloaded in one process, using the same current street pack on both sides (scene hash beginning a537c1fb84b0). Both shader sets, settings, hashes, log, images and viewer are in renders/6570/weather/light/light2. The 6570 camera in this study gives a wider foreground crop than the prior cloud-only test.

On the RTX 4060 Laptop GPU at 896 × 672 with DLSS Ray Reconstruction at 1×, warm up each version for 16 frames then capture 24 frames per image. Use the median of three runs per repeated camera. The cloud bank took 16.13–20.21 ms per frame before and 8.96–9.63 ms after, with medians 19.54 and 9.17. The frontage under a passing shadow took 29.04–41.17 and 19.17–19.88 ms with medians 34.63 and 19.46. These are elapsed capture times including readback and output. The single clear control also moved from 19.08 to 15.96 ms. The renderer's GPU timer averages include zero samples, but their medians suggest that the cloud-heavy view improved (3.38 to 2.36 ms) while detail in secondary light paths increased the cost on the shaded frontage (4.65 to 5.15 ms). Treat those as directional. A faster interactive frame rate across the whole block is unproven. The test excluded the 35.9 s shader rebuild. The new air reduction uses about 1 KiB of additional workgroup memory and no extra scene volume.

## Closed-book exercise

1. Trace sunlight through the moving density to an illuminated sidewalk and then to a shaded porch. Where can work be skipped exactly? Where do approximations enter?
2. Explain why a reflection from glass can move incorrectly if the camera origin is used. What changes when the sidewalk is soaked? Derive the return series.
3. Follow a shaded wall pixel through aerosol extinction, in-scattering, exposure and the output curve. Which stages can alter actual bounce light?
4. Separate shape evolution from translation. Design a control for the performance effect of a shader change while Studio is in use.

A separate solution is in COASTAL_LIGHT_KEY.md.
