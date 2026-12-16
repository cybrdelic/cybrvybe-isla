# Isla Vista static instances and indirect light

## Expected behavior

An unchanged building must keep the same shader instance index, effective visibility mask, mesh addresses, material, current transform and previous transform. Hiding its neighbor can move it into a different slot. Motion history must survive both the frame of an edit and the frame in which motion settles. If acquisition fails during a resize, the staged data has never reached the GPU. Invalidate the batch before returning.

In the large interactive coastal scene the existing prefix scan preserves draw order. Each worker compares only its own output range to the previous conversion. Wind, cloth, rigid bodies, skin, animated nodes, deformed meshes and missing transforms take the conversion path. The cache retains one transform and mesh ID per slot alongside the pooled Vulkan and shader records. A fully unchanged batch can keep the resident metadata. A mixed frame still uploads the complete metadata and updates ray tracing structures as needed. Scene clears, changed topology and replacement metadata break reuse.

Each radiance cell has a single writer in the resolve dispatch. Every occupied cell has a nonzero tag. A buffer clear and eviction both clear the tag and resolved data. A sampled cell uses the original lighting calculation. A tagged cell without samples decays by 0.9985 or 0.72 and is evicted below 0.015, including an abandoned claim. An untagged cell without samples needs no write except the prewarm marker in slot zero. The array still has 262,144 cells of 64 bytes each. Actual memory traffic depends on the workload and GPU.

A steady recorder discards a weak fine-level tap only when both parent fallback and weak-tap reuse are prohibited. A cached first hit may stop only after the recording claim, with exactly zero screen weight, no recording destination, no following ray and no reservoir draw. Every path with a future random consumer keeps its original draws. Hearth entries including unlit ones and residual fluid keep secondary volume evaluation enabled. Water, simulation and contact lists remain intact.

## Reproduction

Run from cybrvybe-isla on Windows using the configured Studio build.

```powershell
python scripts/check_instance_collection.py
python scripts/check_gi_work.py
python src/scene/isla_vista/publish_studio.py --check-shaders
foreach ($mode in @('reference','optimized','reference')) {
    python scripts/studio_agent.py --name "giWalk$mode" --walk --frames 20 --render-check $mode
}
```

Pass the three output directories in that order to `python scripts/check_gi_work.py` to compare the captured frames. The private reference switch also bypasses earlier frame optimizations. The comparisons cover the combined renderer. The CPU tests isolate the two changes. The GI test compiles production idle-cell logic with binary32 literals and uses a double product rounded once as its reference. Every binary32 product here fits in 53 significant bits. The expected tolerance is zero across the full 64-byte record. The shader and frame tests separately check the GLSL implementation on the GPU.

## Verification on December 13

Published Studio host `38724142680e595d8e07666d91eb29a12d130c7542962b3f9e3f5a9460b8241b` matched the source hashes and shader copies. The shader self-test verified 45 files. Both CPU tests passed with exact instance bytes and 262,172 idle-cell cases. The first 768 × 576 reference walk produced `out/agents/giWalkreference-ca365cb76e/frame.png`. The optimized run was canceled in the queue to avoid competing with desktop play. The visual comparison and performance impact remain unverified.

## Closed-book exercise

Trace three frames from scene collection through presentation. In the first, a building and its neighbor are unchanged. In the second, the neighbor becomes hidden and a resize cancels frame acquisition. In the third, a cached first hit has zero screen weight but wins a recording slot. What data must be converted or uploaded, which ray work must continue, and what happens to an empty cell zero and an unvisited cell with weight 0.018 under dynamic lighting?

## Answer key

The first frame can reuse matching slots. A fully unchanged batch can keep the previous upload. The changed visibility forces a new slot mapping and the canceled frame invalidates the staged data. Recollect and upload the new layout before tracing the third frame. The winning ray still supplies the cache even with zero screen contribution. Resolve keeps the marker at one in cell zero. The unvisited cell falls to 0.01296, below the cutoff, so the tag, lighting and directional data clear. The next lighting passes consume the resolved cache and the displayed result uses the same reconstruction settings.
