# Del Playa daylight and shared Studio

Use the existing **Isla Vista - ThreeRT** desktop shortcut. It opens the shared build-fast/cybrvybe_studio.exe in renders/6570/growth at **6570 Afternoon** (preset 32, 1280 × 960). The earlier shortcut is backed up as renders/6570/afternoon/combined/shortcut-before.bin. The camera menu also has **6570 Walk edge** and **6570 Terrace**. The promenade remains preset 0. Both asset folders use the same renderer. **Daylight & materials** controls azimuth, elevation, incident sunlight above the atmosphere, diffuse sky gain and a graduated neutral density filter in stops. Zero stops removes the filter. Clouds are an optional artistic layer and start off.

The final Studio tour used the shared build and the live 31,297,486-triangle export. See renders/6570/afternoon/combined for the log and all four presented frames. Set the PowerShell environment variable `$env:VERIFY_LIVE_GEOMETRY='1'` for the live version of air_studio.py --proof. The frozen-scene comparison below isolates lighting from concurrent changes to palms and paving. The input test in frozen/navigation-result.txt found the wall at 1.207 m in all five sweeps with zero reported camera drift on double-click.

## Sharing the build

Run from cybrvybe-isla on this Windows checkout with the configured build-fast directory.

```powershell
python src/scene/isla_vista/publish_check.py
python src/scene/isla_vista/publish_studio.py
```

The command takes a Windows byte lock, refreshes CMake, hashes the C++ and shader inputs and existing executables, builds to temporary names, checks Studio status, and rejects a stale candidate. The last pair is backed up in build-fast/previous-studio. Windows replaces each executable separately. The publisher attempts a CLI rollback if the Studio move fails. It waits up to two minutes for an open window. Rerun after closing if the timeout expires. Logs and source hashes are in build-fast/publish-studio.log and published-studio.json.

The lock coordinates cooperating publishers. It does not merge source edits, block arbitrary copies, protect independent Ninja invocations or make DLL and shader updates atomic. Use the shared command. The main install and growth export share a second file lock while copying the block, releasing it before render tests. The file watcher still checks the publication marker. Coordinate edits to the same source file and never copy an older executable over Studio.

## Transport model

The invariants are one solar disk, nonnegative radiance, extinction increasing along longer equivalent paths, and an unchanged irradiance field when only the camera filter changes. Expect warmer direct light and longer shadows at lower elevation. The ground blocks the direct beam below the horizon. There is no twilight solve. If the table is missing the previous sky is the fallback.

The offline solver integrates a 60 km spherical shell above a 6360 km planet in three color bands. It separates molecular and aerosol scattering, aerosol absorption and ozone. Direct rays at each primary sample use the local solar zenith and a curved optical depth table. The first scatter retains the full angular phase functions. Higher orders use the angular mean from 24 directions in elevation, 48 azimuth samples for the initial beam and 120 plane-parallel layers with diffuse ground return. Seven orders left 0.266% of the first order at the maximum, exceeding the 0.1% stopping criterion. Fourteen reduced this ratio to 0.000263%.

A 1024 × 384 RGBE table stores 32 sun elevations, 95 sky elevations, one ground row and 128 relative azimuths. Its 868838 bytes on disk use the existing environment sampler. The GPU texture uses roughly 4 MiB including mips. It interpolates by direction each frame. The CPU integrates direct transmission using 128 intervals. Real-time surface pixels get a short, homogeneous air segment in linear HDR. The latter ignores shadows along that short segment and is absent from the offline reference. Assumed aerosol optical depth is 0.0384. No weather or site calibration was performed. This is an RGB approximation with isotropic redistribution for later orders. The filter acts on the entire upper frame, including tree silhouettes.

Background reading includes [Bruneton's atmospheric functions](https://ebruneton.github.io/precomputed_atmospheric_scattering/atmosphere/functions.glsl.html) and [Earth demo parameters](https://ebruneton.github.io/precomputed_atmospheric_scattering/atmosphere/demo/demo.cc.html). The aerosol density and ground reflectance are local assumptions.

## Reproduce the comparison

The proof uses a fixed copy of the growth export under renders/6570/afternoon/frozen. The live project continued to change during testing. Its glTF SHA-256 at capture was 39D0D933409307D6578AC6F446D8E1448DAEE58ECB11D49AA6AB1D0A5B45F988. Preserve this directory for matching reruns. The target, sidewalk and porch concepts are generated art direction. They have no survey status.

```powershell
python src/scene/isla_vista/air.py
python src/scene/isla_vista/afternoon.py air bare noon clear
python src/scene/isla_vista/air_check.py
python src/scene/isla_vista/air_studio.py --proof
Push-Location renders/6570/afternoon/frozen
& '../../../../build-fast/cybrvybe_engine.exe' --scene isla-vista --cam-preset 32 --width 960 --height 720 --scale 1 --headless --reference --samples 128 --render-frame ../reference.png
Pop-Location
```

The independent altitude integral includes tangent and vertical rays. An absolute tolerance of 0.002 is approximately half a linear 8-bit code. Maximum transmittance errors were 0.0000283 for the quadrature and 0.0000802 for the runtime formula. Doubling the vertical and angular resolution changed peak-normalized ground return by 0.0091%, below the 1% allowance for angular discretization. These checks establish internal consistency only.

RTX 4060 Laptop, 960 × 720, DLSS RR at 1×, 40 rendered frames per saved image. Four shots preceded three repeated street captures. The repeats took 315–327 ms per capture for the atmosphere and 395–411 ms with the original sky. Changing system load makes a speedup claim unjustified. The comparison reduces each image to 24 × 18 to measure large color regions. Original mean absolute RGB error was 27.74 of 255, higher sun 29.22, atmosphere without filter 26.23 and afternoon with filter 23.21. Repeat noise was 0.67 per channel at full size for the afternoon. The street sky remains grayer than the target. The 128-sample path trace and real-time output agree within 0.04 codes on average in each sky channel over x 430–599, y 20–99. The path trace shows visible variance in shade. See light.jpg, results.json, checks.json, reference.png and presented.log under renders/6570/afternoon.

## Closed-book exercise

Trace a ray from the camera through open sky and another ending on the porch. Explain how lowering the sun changes the two rays, what happens when the graduated filter is disabled, and why moving a brighter sky around by hand would not provide the same result. Then predict what happens when a second developer adds a source file during linking, and how you would verify the resulting view after publishing. Check your work with AIR_KEY.md.
