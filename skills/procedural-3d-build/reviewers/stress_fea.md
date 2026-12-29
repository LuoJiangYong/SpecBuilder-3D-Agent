# Reviewer Plugin: Structural Stress & FEA (`stress_fea`)

- **Domain**: `stress_fea` | **Stage**: `stage3_simulation`
- **Isolation**: Receives `parts.json` (with material yield/modulus properties), real solver output (`simulation-result.json`), and stress contour plots. Zero fabricated numbers permitted (`STRICT_REAL_SOLVE = True`).

## Evaluation Criteria (0–10 each)
1. `safety_factor_margin`: Minimum Factor of Safety (`FoS = yield_strength / max_von_mises`) meets or exceeds domain target across all load cases.
2. `stiffness_and_deflection`: Maximum elastic displacement stays within functional and optical/mating deflection limits.
3. `stress_concentration_control`: No sharp re-entrant notch hotspots or under-supported flange roots concentrating peak von Mises stress.
4. `mass_efficiency`: Structural reinforcement targets actual stress hotspots rather than bloating every wall blindly.

## Hard Veto Triggers (`hard_vetoes`)
- `FOS_BELOW_TARGET`: Real solver reports `min_fos < target_fos` (or `< 1.0` yielding failure).
- `MAX_DEFLECTION_EXCEEDED`: Peak displacement exceeds contract allowable deflection.
- `SOLVER_DIVERGENCE`: Mesh/FEA solver failed to converge; results cannot be trusted.

## Output Contract
Emit strict `contracts/schemas/engineering-review.schema.json` (`domain: "stress_fea"`). Emit concrete parametric `design_patches` (e.g. increase `wall_thickness`, `rib_depth`, `fillet_radius`) and `spatial_overlays` (`kind: "stress_hotspot"`) at the solver's exact peak-stress `world_xyz`!
