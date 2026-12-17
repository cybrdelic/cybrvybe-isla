# Isla Vista cloud detail and sun shadows

The visible cloud and the primary sun shadow must sample the same moving density in world space. Direct lighting through the volume uses the direction already chosen for scene visibility, including transmission through foliage. Positions above the layer and clear conditions should yield unit transmission. Expect sharper edges and better correspondence where sunlight breaks through the deck. Expect some residual integration error close to the horizon, more work in crowded skies and possible shimmer in wind.

## Method

The frozen baseline integrates about every 7 m on camera rays and estimates shadows using nine samples of a smoothed coarse density. The new camera march targets 4 m (32 to 144 samples). A rotated final noise octave and stronger erosion break up lobes. Seven nonuniform samples toward the sun and a density probe toward the top approximate self-shadowing. Two scattering lobes and an empirical diffuse term approximate in-cloud light. This remains an approximation of multiple scattering.

In sky.glsl, cloudDensity serves the visible volume and cloudSunRay. The latter integrates Beer–Lambert extinction at midpoint intervals targeting 7.4 m (20 to 72 samples). It skips empty space and saturated cores by bounding the signed noise and stops in deep shadow beyond optical depth eight. The remaining transmission there is below 0.00034. The direct lighting shader and path-traced reference use the same solar-disk sample for scene and cloud visibility. Secondary real-time paths retain the lower cost nine-step model. No additional volume texture, GPU buffer or external asset is required. The extra procedural evaluations cost arithmetic and may increase register pressure.

## Reproduction and measurements

Run from cybrvybe-isla. Results live in renders/6570/weather/cloud. The private shader snapshots inside before and after preserve the alternatives. Use an unused label to snapshot a new candidate. The report rejects mismatched engines and packs and unexpected shader changes.

```
python src/scene/isla_vista/publish_studio.py --check-shaders
python src/scene/isla_vista/cloud_run.py before
python src/scene/isla_vista/cloud_run.py after
python src/scene/isla_vista/cloud_check.py
python src/scene/isla_vista/cloud_ground.py
python src/scene/isla_vista/cloud_report.py
python src/scene/isla_vista/cloud_current.py
```

Open review/compare.html. The slider uses fixed exposure, sun and cameras, 16000 environment strength and 132000 lux. The default 34% cover leaves the house in full sun at time zero, so 53% exposes the transition in the paired shadow, road and porch views. The overhead animation shows the cloud-only integral on a horizontal plane, sampled every metre and translated continuously at 3.6 m/s. The center is (90, 1, 16). The chart selects a two-minute window around the largest difference between the baseline and the new fine reference. Full statistics cover 1,200 one-second samples per setting.

The independent NumPy integration uses unpruned density and 256 trapezoidal intervals. For the old field the reference is 256 midpoint intervals with full original detail. Compare each approximation to its own field. Primary center-ray mean absolute error and 95th percentile in percentage points of incident direct light follow.

| Cover | Old mean | New mean | Old p95 | New p95 |
|---|---:|---:|---:|---:|
| 34% | 5.71 | 0.34 | 22.94 | 1.74 |
| 53% | 5.43 | 0.31 | 25.26 | 1.35 |

A one-point mean target keeps average error below one hundredth of full sunlight. Allow four points at the 95th percentile for rapidly changing edges. Doubling to 512 intervals on every tenth sample (120 checks, ten seconds apart) changes the new reference by under 0.001 points on average. Sampling 12 directions across the disk at those times yields under 0.08 points mean error against the same directions at 256 intervals. This tests the numerical method. GPU rounding, temporal reconstruction, color rendering and agreement with real weather are outside that test. See review/error.json and review/trace.png.

The NVIDIA GeForce RTX 4060 Laptop GPU ran Vulkan, DLSS Ray Reconstruction at 1×, 960 × 720, 32 real frames per capture. After one warm-up and one default house capture, the three 53% captures took 52.8–65.5 ms per rendered frame before (median 63.6), 104.4–108.4 ms after (median 107.5), and 129.5–140.0 ms in the rerun (median 136.3). These are headless wall times including capture. Concurrent Studio activity and variable clear-sky control times prevent attributing the full difference to shaders. Longer integration is a real cost. Interactive latency was not measured. Studio's own capture is studio.jpg, with active.json for the camera and file checks. The shared publication already included the tested shaders.

## Closed-book exercise

1. Trace the path from a receiver at y = 1 to the cloud deck and calculate the center-ray sample count for the normalized direction (−0.744, 0.402, 0.534). What changes for a receiver inside or above the deck?
2. Trace a camera sample and sun sample to the same position. What prevents drift? Derive a conservative bound for skipping the four noise octaves.
3. Follow the density through extinction, surface visibility and the camera integral. When does the background remain unchanged?
4. Compare both estimates at the center of the map. What reference isolates solver error? How far does the footprint travel in 20 seconds? Why can a JPEG differ from the map?
5. What does the disk check measure, and where could failure still occur?

Check CLOUDS_KEY.md afterward.
