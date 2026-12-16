# Answer key

1. A camera ray integrates opacity and incoming light through the eroded volume. Occupied points also sample extinction toward the sun. A shadow ray from the paving samples the same broad field with nine steps and a filtered boundary. Narrow wisps can differ.
2. The guided direction samples the reflected light at the actual intersection. Every estimate divides by the weighted sum of the proposal densities, and the shader averages the estimates. The white-sky check should give one, including when the two lobes overlap.
3. Humidity affects the aerosol scattering and extinction coefficients. Optical depth integrates these coefficients along the ray. Longer segments accumulate a larger difference.
4. The first cross section remains at its rest position. Each subsequent centre advances by an orthogonally rotated rest segment. The frond transform moves both the rib and the attached blade together. Compare repeated near and distant poses with a stable, warmed renderer, the same export and a constant competing GPU workload. Include refit time and present intervals. Changing the second renderer's workload between tests invalidates a speedup claim.
