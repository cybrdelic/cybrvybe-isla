# Collision and previous-frame checks

Run `python scripts/check_collision_cache.py` from cybrvybe-isla with the existing Windows Release build. It compiles the current physics source, exercises the same transform helper and disk reader in a separate CPU executable, and writes only below out/collision-cache-check. No renderer is created.

## Design

- Each output must contain exactly the transform matrix observed at the snapshot instant. A source comparison alone cannot detect an independent previous-matrix edit. The dense path checks the source and the saved result in blocks of 64, repairing stale results and recomputing changed blocks. A pool reorder, missing component or small scene takes the direct lookup path. The two retained arrays cost approximately 2.68 MB for 25,748 entries. A scene where everything moves can pay extra comparison and copy costs.
- All static tree nodes, triangle indices, hit ordering and world-space transforms stay intact. The existing disk format is opened read-only on Windows. The view is owned by the tree until the scene releases it. The loader checks header, key, counts and byte length, then uses the original heap loader or builder on failure. Other platforms retain that loader. During scene upload, the 17 million triangle cap limits ordinary heap-backed preparation. Additional mapped trees can cover the wall and the route even when the road consumes the allocation budget. Preparation touches intersecting branch and leaf pages along the first 14 metres and yields when upload finishes. A teleport still queries the original tree. Page faults and an uncached tree build can stall the first query.
- The private baseline keeps full matrix evaluation and the heap reader. Dense reuse should be faster for mostly static streets. Opening a mapped tree should avoid the startup allocation and copy, but a full traversal still needs the payload.

## CPU evidence

Core i7-13620H, Windows, MSVC Release /O2, 13 December 2026. The Studio publisher was compiling concurrently. Timings are illustrative and do not predict FPS. See [the captured log](../out/collision-check.log).

The check warmed the transform cache with an initial correctness pass. Each repetition moved 15 of 25,748 entries and timed 80 snapshots per method. Direct means were 7.09, 10.41 and 11.29 ms per snapshot. Reuse means were 1.58, 1.53 and 1.74 ms. Threshold for differences was zero bytes, including teleports, stopping, direct edits to previous matrices, swap-removal and pool recreation.

The real garden wall payload contained 1,048,575 nodes and 2,360,004 triangle indices. Heap reads took 1837, 272 and 234 ms. Opening the view after each read took 0.28, 0.29 and 5.97 ms. Comparing all bytes took 96, 109 and 87 ms. The first heap read had no explicit warmup and each map benefited from that read. Both arrays matched exactly each time. The check also rejected deliberately short and mismatched fixtures. Without a local wall cache the fixture runs alone.

## Closed-book exercise

Follow a character teleport from transform snapshot through a ray query into a wall outside the prepared path. What happens if animation also overwrites previous state, or the wall has no valid cached tree?

<details>
<summary>Answer key</summary>

At the next snapshot, a changed source recomputes its block. An unchanged source with an edited destination restores the saved result. Missing components take the sparse path. The query still visits the wall through the normal broad phase and traverses its exact tree. Pages outside the prepared path can fault in. An unavailable mapping falls through to the heap loader and ultimately to a synchronous tree build on a true cache miss.
</details>
