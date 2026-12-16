# Isla Vista diffuse lighting and traversal audit

See the [installed fixes and follow-up measurements](street-gi-fixes.md) for the subsequent solo profiles.

The installed growth scene runs a custom spatial hash cache. Its fastest route ends a path after a usable lighting lookup. Its recording route can continue tracing after a hit. The largest avoidable cost is still an open measurement. No scene asset, shortcut, quality setting or installed shader was changed in this audit.

## What is measured

The previous [isolated extended diagnostic](../out/agents/streetDetail-614af827bf/detail.json) timed diffuse GI at 10.88 ms and the GPU interval at 20.38 ms (medians, RTX 4060 Laptop, preset 32, DLSS RR Balanced, 742 × 556 to 1280 × 960, 400 frames after 20 warmup frames). That trace recorded the resolve dispatch at 0.061 ms. This excludes lookups and recording inside GI.

I rechecked the [earlier stationary probe](../out/agents/streetGI-85cce0d0ac/detail.json) against its per-frame timestamps, attributed to the preceding submission. Each mode ran 16 times after 36 warmup frames. GPU time varied with shading mode. The probe predates the latest shader changes.

| Private diagnostic mode | Median GI ms | First / second half ms |
| --- | ---: | ---: |
| All work | 7.64 | 7.65 / 7.64 |
| Stop after shading the first hit | 4.82 | 4.83 / 4.80 |
| One path on shaded coastal walls and overhangs | 6.28 | 6.28 / 6.29 |
| One path on leaves | 6.85 | 6.84 / 6.88 |
| Stop after two shaded bounces | 6.90 | 6.87 / 6.93 |

The 1.36 ms wall contrast includes the entire second sample. It cannot isolate cache bypass. The contrasts overlap and removing samples affects fidelity. The normal shader is unchanged.

## Why paths keep running

1. [Dispatch](../shaders/pathtrace_gi_body.glsl#L150) selects an extra ray for shaded diffuse coastal walls and overhangs. For its stratified two-ray case, the second path disables both cache lookup and recording and also skips the fast secondary-ray limit. Other coastal second samples disable the query role but can still be recorders. Ordinary secondary leaf rays can query the cache.
2. [Eligibility](../shaders/subpath_diffuse.glsl#L145) skips certain materials, thin surfaces and short distances for first-hit queries. A missing or weak cell can cause a coarser lookup. A failed primary lookup may extend the depth allowance and try to populate the cache.
3. [Accepted lighting](../shaders/subpath_diffuse.glsl#L224) usually terminates a query. Screen stabilization can instead set visible throughput to zero and keep tracing to record fresh indirect light. If the cell claim fails, the path may still need to consume random draws used by later rays or reservoirs. The sparse early exit handles only the independent final path with no recording destination.
4. The [hash](../shaders/common.glsl#L551) chooses one of 262,144 cells. An occupied slot with another tag can reject a recording. [Resolve](../shaders/cache_resolve.comp#L14) also discards a one-sample cell on the next empty frame because 1/128 times the decay is below 0.015. The shader comment estimating 95% query hits is unverified.

## Execution coherence

The [installed SPIR-V inspection](../out/gi-audit/selector.json) found one reorder instruction in the specular module and zero in GI. The GI module contains four inline ray query initialization sites. These are static instruction counts. Register allocation, hardware utilization and execution frequency require runtime evidence.

The offline selector replay ran the shader's 32-bit hash on all 742 × 556 dispatch coordinates for 64 frame indices starting at 36. An independent integer implementation checked selected values with zero tolerance. The steady mask assigned 12.498% of coordinates to recording before surface tests. In three hypothetical layouts of 32 neighboring pixels (32 × 1, 8 × 4 and 4 × 8), 98.62% of complete groups mixed both roles. The warm or dynamic-light mask assigned 25.005% to recording, mixing over 99.98% of those groups. This predicts divergence risk. Actual GPU lane mapping, sky rejection, dynamic surfaces and early exits can change the result. The [previous scheduling trial](../out/agents/solar-range/performance.md) also gives a reason to verify live state before introducing another reorder site.

## Geometry screen

[Bounds and exact triangle grouping](../out/gi-audit/overlap.json) use the authored pack before runtime avatar and wind changes. Of 25,539 visible entries, 25,472 pass the packed diffuse mask. None of the 67 alpha-flagged entries pass that mask. The engine excludes high-transmission glass. This makes alpha micromaps a weak first candidate for this specific GI pass.

The preset 32 origin, approach and wall positions lie inside the same eight bounds. Seven palm collar meshes each span roughly 213 × 123 metres horizontally. The remaining court mesh spans 182 × 84 metres. The comparison changes only the enclosing boxes for these eight meshes. It groups triangle centroids by a world XZ grid and recomputes bounds over all three original vertices. All 132,308 triangle IDs occurred exactly once per variant. Every vertex remained inside its box. World bounds were checked against eight transformed corners within 1e-9 m for double-precision roundoff. Scalar ray clips matched the vectorized tests on the checked rays.

| Grouping | Boxes | Camera mean | Approach mean | Wall mean |
| --- | ---: | ---: | ---: | ---: |
| Original | 8 | 8 | 8 | 8 |
| 32 m | 161 | 0.941 | 0.270 | 0.970 |
| 16 m | 222 | 0.931 | 0.268 | 0.957 |
| 8 m | 303 | 0.680 | 0.012 | 0.572 |

The camera test used 3,072 segments of length 20 m. Each other origin used 2,048 deterministic spherical directions of length 5 m. Values count candidate box intersections for the eight meshes only, without closest-hit pruning. The full-scene baseline medians were 18, 9 and 16. These tests cannot determine actual hardware visits or ms saved. The 32 m case deserves the first GPU comparison because it adds the fewest entries and its maximum was seven, while finer variants hit 14 on some rays. Splitting has costs in memory, build time and instance management. Keep the original as a baseline.

## Reproduction and verification

From cybrvybe-isla, the first three checks run without a renderer.

```powershell
python scripts/audit_street_selector.py
python scripts/audit_street_bounds.py
python scripts/audit_street_gi.py check
```

The private Vulkan host compiled. The engine compiler accepted the original, counter and cost ray generation modules both with and without SER. See [compiler results](../out/gi-audit/shadercheck.log). Synthetic checks exercise aggregation and one-frame-delayed timestamp assignment. The exclusive launcher stopped before device creation because the desktop was still parked with private rendering disabled. No new GPU timing, driver register count, occupancy or cache hit rate can be claimed.

With Studio fully exited, `python scripts/audit_street_gi.py suite` builds privately and runs the following probes sequentially through the Studio queue. Each successful directory under `out/agents/pathAudit*` receives a receipt, presented capture, preview, trace and `gi-audit.json`. Each run checks one renderer, unchanged preset, no frame generation and an actual RT GI pass. It never publishes or saves a modified shader into the normal donor cache.

- Count on fixed and moving cameras. Ignore 36 warmup frames and the unreturned final fence. Count selected paths, attempted/accepted lookups, cache exits before the depth limit, continued recorders, claims, primary and shadow candidates and active lanes at instrumented sites. Counters use an appended buffer range outside all normal cache buckets. These probe timings are unsuitable for FPS comparisons. Active lanes at individual sites cannot measure hardware occupancy. Early exits bound opportunities for avoided work, not the exact counterfactual bounce count.
- Compare four routing cases over 160 stationary timestamps, 40 per case. Keep the current shader, allow a recorder on the split second path, allow a cache query there, or omit that path as a diagnostic control. That last control keeps the normal denominator and can darken the output. All modes share temporal history. The final capture resumes normal routing. Do not promote a variant without separate matched-camera image and motion tests.
- Ask the driver for executable statistics on the unmodified shader modules. Available fields depend on the Vulkan driver. If register or spill counts are absent, use Nsight Graphics on an isolated capture. SPIR-V size and subgroup counters cannot substitute for those measurements.

## Closed-book exercise

Follow a second stratified wall sample and a first-hit recorder through the query, claim and resolve stages. Why can a high lookup hit rate coexist with a long frame? Would reducing the eight boxes to fewer candidates establish that the GPU meets 10 ms?

<details>
<summary>Answer key</summary>

The wall sample bypasses the cache and takes the longer depth allowance. A recorder can use cached light for the pixel and still trace a suffix to refresh the cell, or preserve random draws after a failed claim. The lookup denominator excludes bypassed and ineligible paths. Divergent continuation can leave few lanes active. Smaller boxes can reduce candidate intersections but add instances. Only a full GPU interval and presented frame timings on equivalent imagery can establish the budget.

</details>
