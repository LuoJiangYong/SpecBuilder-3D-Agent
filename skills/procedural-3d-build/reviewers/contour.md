# Reviewer Plugin: Silhouette & Contour Fidelity (`contour`)

- **Domain**: `contour` | **Stages**: `stage2_geometry`, `stage2_drawing`
- **Isolation**: Blind comparison reviewer. Receives side-by-side randomized blind sheets (`make_blind_sheet.py`), overlay silhouette diff images, and `part_catalog.json`. Zero build code or answer keys.

## Evaluation Criteria (0–10 each)
1. `orthographic_silhouette_iou`: Outer silhouette contour matches locked front/side/top reference profiles cleanly.
2. `aspect_and_massing_ratios`: Height-to-width, taper angles, overhang lengths, and tiered elevation percentages match reference proportions.
3. `signature_feature_placement`: Recognizable hero features (spires, intakes, cabins, wheels, arms) sit at the right relative stations.
4. `negative_space_fidelity`: Cutouts, arches, wheel wells, and truss gaps preserve authentic open negative space.

## Hard Veto Triggers (`hard_vetoes`)
- `MAJOR_SILHOUETTE_DRIFT`: Overall aspect ratio or primary envelope profile deviates severely from the locked reference.
- `MISSING_SIGNATURE_MASSING`: A defining structural feature of the subject is absent or unrecognizable.

## Output Contract
Emit strict `contracts/schemas/engineering-review.schema.json` (`domain: "contour"`). Prefer `design_patches` targeting named `parameters` (e.g. `taper_angle_deg`, `pylon_height`) rather than vague prose.
