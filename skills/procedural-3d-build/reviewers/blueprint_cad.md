# Reviewer Plugin: CAD Blueprint & 2D Drawing Auditor (`blueprint_cad`)

- **Domain**: `blueprint_cad` | **Stages**: `stage1_blueprint`, `stage2_drawing`
- **Isolation**: Receives `parts.json`, deterministic SVG blueprints, 3D-exported 2D HLR/cutaway drawings, and reference images. Zero build `.py` scripts.

## Evaluation Criteria (0–10 each)
1. `dimension_closure`: Global bounds, section envelopes, elevation datums, and named `parameters` close mathematically with zero missing critical dimensions.
2. `interface_and_tolerance_integrity`: Every cross-section seam declares explicit `owner_part_id`, `mating_part_id`, `mate_type`, and safe tolerance stack-up.
3. `section_cutaway_clarity`: Internal wall thicknesses, concentric cavities, and structural load paths are legible in cutaway views with zero undeclared interference.
4. `bom_and_reference_completeness`: All visible reference features map to explicit `part_id`s and materials in the BOM.

## Hard Veto Triggers (`hard_vetoes`)
- `UNRESOLVED_VIEW_CONFLICT`: Reference contradiction left undocumented in `conflict_resolutions`.
- `MISSING_INTERFACE_MATING_OWNER`: Shared seam lacks clear male/female ownership or mating tolerance.
- `TOLERANCE_STACKUP_OVERFLOW`: Cumulative interface tolerances consume nominal clearance.

## Output Contract
Emit strict `contracts/schemas/engineering-review.schema.json` (`domain: "blueprint_cad"`). Express dimensional fixes as structured `design_patches` targeting named `parameters` or `datums` whenever possible.
