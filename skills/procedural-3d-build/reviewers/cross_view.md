# Reviewer Plugin: Cross-View Consistency (`cross_view`)

- **Domain**: `cross_view` | **Stage**: `stage0_ortho`
- **Isolation**: Receives locked concept/official plates and orthographic views (`front`, `side`, `top`, `rear`). Zero build code.

## Evaluation Criteria (0–10 each)
1. `dimensional_alignment`: Overall height, length, width, and major elevation datums align identically across front/side/top/rear plates.
2. `feature_correspondence`: Every signature feature (nozzles, pylons, hatches, treads, vents) appears at consistent coordinates across all visible views.
3. `orthographic_projection_purity`: Zero perspective foreshortening or vanishing-point convergence inside orthographic plates.
4. `symmetry_and_pitch`: Radial or bilateral symmetry counts match between top plan and elevation views.

## Hard Veto Triggers (`hard_vetoes`)
- `CROSS_VIEW_SCALE_MISMATCH`: Major dimension disagrees by > 8% between two orthographic views without explicit resolution.
- `MISSING_MAJOR_FEATURE_ACROSS_VIEWS`: A primary structural assembly appears in one view and vanishes in another.
- `PERSPECTIVE_DISTORTION_IN_ORTHO`: Strong camera perspective makes orthographic measurement unusable.

## Output Contract
Emit strict `contracts/schemas/engineering-review.schema.json` (`domain: "cross_view"`). Record every view contradiction in `spatial_findings` so Lead can either regenerate only the faulty angle or log an explicit `conflict_resolutions` entry.
