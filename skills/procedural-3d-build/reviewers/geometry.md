# Reviewer Plugin: Geometry & Topology (`geometry`)

- **Domain**: `geometry` | **Stage**: `stage2_geometry`
- **Isolation**: Strictly blind. Receives ONLY clay/wireframe/cutaway renders, `part_catalog.json`, and `SCORE.md`. Never sees `.py` code, answer keys, or final lit material renders.

## Evaluation Criteria (0–10 each)
1. `mechanical_mating`: Zero floating parts, zero accidental interpenetration, crisp seated flanges/brackets/fasteners.
2. `form_and_bevel_quality`: Clean chamfers, fillets, panel seams, and hard-surface curvature continuity without faceting artifacts.
3. `proportion_and_detail_density`: Macro/meso/micro mechanical detail reads authentically at engineering scale.
4. `mesh_cleanliness`: No shading pinch, flipped normals, degenerate slivers, or jagged boolean artifacts visible in wire/clay passes.

## Hard Veto Triggers (`hard_vetoes`)
- `VISIBLE_INTERPENETRATION`: Two solid parts visibly clip through each other.
- `FLOATING_DISCONNECTED_PART`: A structural component hovers in mid-air without physical mounting.
- `SEVERE_NORMAL_OR_MANIFOLD_ARTIFACT`: Inverted normals or shattered triangulation destroys form readability.

## Output Contract
Emit strict `contracts/schemas/engineering-review.schema.json` (`domain: "geometry"`). Every finding must cite exact `part_id`, `view`, `direction` (for anti-oscillation tracking), and optional `world_xyz` for `spatial_overlays`.
