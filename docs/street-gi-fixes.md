# Isla Vista street rendering fixes

Measured on December 13, 2026, local time. The [previous audit](street-gi-audit.md) identifies the shader and candidate meshes. This follow-up tests them in the actual growth scene. The desktop session was closed and stayed closed. Studio build `5044a95f57ac` is published for the existing shortcut.

## Play measurements

Windows, Vulkan, RTX 4060 Laptop, i7-13620H, 16 GB RAM. Growth camera 32, 56,798,606 scene triangles, Play profile, DLSS 4.5 Ray Reconstruction Balanced preset E at 742×556 to 1280×960. Each private session held the solo profiling lease. No generated frames. The first 20 frames of each run are excluded. Frame and pass columns are milliseconds. GPU is the median of per-frame sums of timed GPU passes. FPS uses the elapsed sampled frame time.

| Run | Frames used | FPS | Median frame | p95 frame | GPU | Diffuse GI | Primary rays | CPU sim |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| [Fixed control](../out/agents/giTrialbaseFixed-d048d655dd/detail.json) | 100 | 54.15 | 18.35 | 19.95 | 15.94 | 8.30 | 1.36 | 1.92 |
| [Fixed installed](../out/agents/streetFixedGI-add6f272ee/detail.json) | 100 | 56.56 | 17.74 | 18.22 | 15.43 | 7.90 | 1.23 | 1.57 |
| [Walk control](../out/agents/giTrialbaseWalk-80c60518b8/detail.json) | 300 | 46.74 | 21.46 | 24.82 | 18.67 | 9.58 | 1.68 | 2.08 |
| [Walk installed A](../out/agents/streetWalkGI-f668ae2abe/detail.json) | 300 | 49.72 | 19.55 | 23.41 | 16.99 | 8.43 | 1.51 | 1.71 |
| [Walk installed B](../out/agents/streetWalkGI-f62ad7f984/detail.json) | 300 | 49.22 | 19.83 | 23.85 | 17.14 | 8.48 | 1.52 | 1.82 |

A pavement update changed the scene during the investigation. The table uses only the newer pack. The scripted walk advances with elapsed time. The faster runs ended near z = 17.17 m and the control near 15.48 m. The 5.3–6.4% FPS increase is a route measurement with one control, not an exact per-view speedup. CPU simulation work varied with movement. The stationary camera was identical. All runs captured a presented game frame. See the [control](../out/agents/giTrialbaseFixed-d048d655dd/frame.png), [installed view](../out/agents/streetFixedGI-add6f272ee/frame.png) and [walking avatar](../out/agents/streetWalkGI-f668ae2abe/frame.png).

Neither new walk had a timed GPU sum at or below 10 ms. Diffuse GI alone uses about half the measured GPU time. Reconstruction took 2.86–2.88 ms, direct resampling 1.84–1.85 ms and specular tracing 1.58–1.60 ms. These overlap CPU work, so adding CPU simulation time to GPU timings would overstate the frame cost. The initial installed run included shader compilation. After seeding, both walks reused all 19 pipelines. First interactive frame still took 12.21–13.87 seconds including pack load and GPU upload.

## Decisions and checks

1. Retain both directional wall samples. The second can now stop at a validated cache hit. A miss, cold cache or ineligible hit keeps the original bounce budget. Omitting the second sample in a private cost probe darkened the result. The fastest query-only trial could shorten a miss, so it was excluded.
2. For coastal diffuse GI use a second tagged bucket in the same table. XOR with the masked odd tag gives a distinct in-range index. Check both tags before using data. Reuse a matching alternate even when the first slot has expired. Claim empty slots atomically and leave unrelated occupants alone. If both are busy, skip recording. The noncoastal path retains single-slot behavior. Other lighting passes still use their original lookups.
3. Partition 13 static opaque palm and court groups into 243 GPU acceleration structures by 32 m triangle-centroid cells. Each triangle retains its full vertices, winding and material. A triangle crossing a boundary expands its owner's bounds. Invalid indices, dynamic geometry and alpha-tested meshes bypass splitting. The added 230 GPU pieces cost extra acceleration structures and instance records. The CPU entities, collision geometry and selection IDs stay intact. A private scene-level split [improved primary rays](../out/agents/giTrialbaseTileWalk-22aa94a152/result.json) but added entities and returned only 45.23 FPS.
4. Leave diffuse shader execution reordering off. A [four-way trial](../out/agents/giTrialregroupFixed-b6fd2c8830/modes.json) favored regrouping after cache exits within that experimental shader. Standalone builds made the decision clearer. The [cache variant](../out/agents/giTrialqueryaltfullFixed-167ff111ef/result.json) used 7.83 ms for GI and the [same variant with SER](../out/agents/giTrialqueryaltfullserFixed-624292cc3b/result.json) used 9.90 ms. The [driver probe](../out/agents/pathAuditstatsFixed-130b94ad09/gi-audit.json) did not expose ray-generation executable statistics, so the cause of that slowdown remains unresolved. Specular SER is unchanged.

### Counter control

The [original shader](../out/agents/giTrialoriginalCountWalk-9316249b4c/gi-audit.json) and [installed shader](../out/agents/pathAuditcountWalk-64e0f7ea2c/gi-audit.json) used the same instrumented executable and split geometry. Both walks ended near z = 15.48 m. Each includes 283 counter frames after 36 warm-up frames and one delayed readback. Counter instrumentation adds work, so only the uninstrumented runs above supply FPS.

| Metric | Original | Installed |
|---|---:|---:|
| Blocked cache claims | 41.23% | 23.33% |
| Accepted primary queries | 83.02% | 89.88% |
| Paths ending on cache hits | 36.36% | 51.89% |
| Traced segments per path | 1.701 | 1.452 |

### Validation

The sorted oriented triangle multisets matched exactly for 184,064 triangles, including all vertex bytes and duplicate counts. Serial and parallel instance records matched for unchanged, moving and removed entities, including child addresses. The offline claim test exercised 2,621,440 slot combinations. It is a sequential policy check. Live counter runs exercised GPU contention.

At the matched 120th frame, [8-bit RGB differences](../out/gi-audit/frames.json) averaged 1.54 levels in absolute value with p95 of 6 and signed mean +0.055. For the shaded facade crop (675,515), 68×90, absolute mean was 0.69 and signed mean −0.052. The other two facade crops also shifted by less than one quantization step in signed mean. This checks for systematic darkening against the prior rendering. Wind and temporal reconstruction vary and no high-sample ground truth was available. The comparison cannot rule out all artifacts.

## Reproduction

Run the checks from the project root. Keep the desktop session closed for the solo profiles. The trial runner changes private shader copies only. The original-shader trial retains the installed geometry. Run folders under `out/agents` contain the logs, screenshots and frame times. Use `scripts/compare_street_profiles.py`, `scripts/report_street_detail.py` and `scripts/check_street_compute.py` with the resulting walk folders. The historical controls in the table used host `af45ad1124`.

```powershell
python scripts/check_street_clusters.py
python scripts/check_instance_collection.py
python scripts/check_gi_work.py
python scripts/audit_street_gi.py check
python scripts/studio_agent.py --status
python scripts/studio_agent.py --name streetFixedGI --avatar --preset 32 --frames 120 --profile play --solo-profile
python scripts/studio_agent.py --name streetWalkGI --walk --preset 32 --frames 320 --profile play --solo-profile
python scripts/studio_agent.py --name streetWalkGI --walk --preset 32 --frames 320 --profile play --solo-profile
python scripts/audit_street_gi.py build
python scripts/audit_street_gi.py count --walk --frames 320
python scripts/street_gi_trials.py original --count --walk --frames 320
```

## Closed-book exercise

Trace a wall triangle crossing a grid boundary from the CPU scene through ray traversal and the second diffuse sample. What happens if the home bucket holds another key and the alternate has a usable sample? What if both buckets hold unrelated keys? Which measurement decides whether to enable diffuse SER, and what still prevents 100 real FPS?

<details>
<summary>Answer key</summary>

The centroid selects one GPU piece. Its bounds enclose all three vertices. The child instance carries the original entity ID, material, motion and shadow state with its own geometry addresses. An eligible second sample checks the alternate tag and confidence and can reuse its radiance. With two mismatches, it traces with the full miss budget and a failed claim leaves the occupants intact. Standalone GI cost rose from 7.83 to 9.90 ms with SER. Even the improved walks spent about 17 ms in timed GPU passes against a 10 ms total frame budget.

</details>
